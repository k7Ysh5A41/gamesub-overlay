"""Install an independently verified four-library release beside the active database."""
from contextlib import ExitStack
from dataclasses import dataclass
import io
import hashlib
import json
from pathlib import Path, PureWindowsPath
import re
import tempfile
from urllib.request import HTTPRedirectHandler, Request, build_opener
from zipfile import ZipFile

REPO = 'liusihang/Veyra-LocalizationPlus'
API = f'https://api.github.com/repos/{REPO}/releases?per_page=50'
LIBRARIES = ('Radio', 'Music', 'NPC', 'Police')
CHUNK = 1024 * 1024
MAX_EXPANDED = 10 * 1024**3


class SecureRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not newurl.startswith('https://'):
            raise ValueError('Expected an HTTPS download')
        return super().redirect_request(req, fp, code, msg, headers, newurl)


@dataclass(frozen=True)
class Archive:
    name: str
    url: str
    size: int
    digest: str


# Verified upstream distribution. Both GPU editions ship GameSub data, not GPU-specific indexes.
FULL_VERSION = '2.2.5.9'
FULL_PARTS = (
    (1887436800, '77334fb2b68aed89226b6058ce5d2187d0cca661871447dc54422b2833bb155a'),
    (1887436800, '58c4e4b5c4e834e0b722970e174d37029e2143b7ba3b5f2d007acae4d4fd9b49'),
    (1242689553, '96675b5e2210c3cd5d4461f489c6824235ec67c2e3e057313aca6085948a9c7d'),
)


def full_release():
    base = f'https://github.com/{REPO}/releases/download/v{FULL_VERSION}/'
    files = []
    for i, (size, digest) in enumerate(FULL_PARTS, 1):
        name = f'Veyra-LocalizationPlus-{FULL_VERSION}-NVIDIA-Full-Windows-x64.zip.{i:03d}'
        files.append(Archive(name, base + name, size, digest))
    return FULL_VERSION, files


class JoinedZip(io.RawIOBase):
    """Seek across the three byte ranges without writing a second 5 GB archive."""
    def __init__(self, streams):
        self.parts = [(f, f.seek(0, 2)) for f in streams]
        self.length = sum(size for _, size in self.parts)
        self.pos = 0

    def seekable(self):
        return True

    def tell(self):
        return self.pos

    def seek(self, offset, whence=0):
        pos = (0, self.pos, self.length)[whence] + offset
        if pos < 0:
            raise OSError('Negative ZIP offset')
        self.pos = pos
        return pos

    def read(self, size=-1):
        remaining = self.length - self.pos if size < 0 else size
        offset = self.pos
        chunks = []
        for stream, length in self.parts:
            if remaining <= 0:
                break
            if offset >= length:
                offset -= length
                continue
            stream.seek(offset)
            block = stream.read(min(remaining, length - offset))
            chunks.append(block)
            self.pos += len(block)
            remaining -= len(block)
            offset = 0
        return b''.join(chunks)


def release(records):
    """Only accept complete standalone releases with all four checksums in the release notes."""
    for record in records:
        tag = record['tag_name']
        match = re.fullmatch(r'localizationplus-db-(\d+(?:\.\d+){2,3})', tag)
        if not match or record.get('draft') or record.get('prerelease'):
            continue
        version = match[1]
        notes = record['body'].replace('\r', '')
        assets = {a['name']: a for a in record['assets']}
        result = []
        for library in LIBRARIES:
            name = f'LocalizationPlus-Database-{library}-{version}.zip'
            hashes = re.findall(r'^([a-f0-9]{64})  ' + re.escape(name) + '$', notes, re.M)
            item = assets.get(name)
            if not item or len(hashes) != 1 or not 0 < item['size'] <= 3 * 1024**3:
                raise ValueError(f'Invalid database release: {name}')
            if item.get('digest') and item['digest'] != 'sha256:' + hashes[0]:
                raise ValueError(f'Conflicting SHA-256: {name}')
            url = f'https://github.com/{REPO}/releases/download/{tag}/{name}'
            result.append(Archive(name, url, item['size'], hashes[0]))
        return version, result
    raise ValueError('No standalone LocalizationPlus database release found')


def latest():
    with build_opener(SecureRedirect()).open(Request(API, headers={'User-Agent': 'GameSubOverlay'}), timeout=15) as r:
        return release(json.loads(r.read(4 * CHUNK)))


def fetch(archive, cache, progress):
    """Resume only when the server confirms the requested range. Rehash the complete file."""
    path = cache / archive.digest
    if path.is_symlink() or (path.exists() and (not path.is_file() or path.stat().st_nlink != 1)):
        raise ValueError('Invalid download cache entry')
    offset = path.stat().st_size if path.exists() else 0
    if offset < archive.size:
        headers = {'Range': f'bytes={offset}-'} if offset else {}
        with build_opener(SecureRedirect()).open(Request(archive.url, headers=headers), timeout=45) as r:
            if r.status == 200:
                offset = 0
            elif r.status != 206 or r.headers.get('Content-Range') != f'bytes {offset}-{archive.size-1}/{archive.size}':
                raise ValueError('Unexpected download range')
            with path.open('ab' if offset else 'wb') as out:
                while block := r.read(CHUNK):
                    offset += len(block)
                    if offset > archive.size:
                        raise ValueError(f'Unexpected size: {archive.name}')
                    out.write(block)
                    progress(archive.name, offset, archive.size)
    if offset < archive.size:
        raise OSError(f'Incomplete download: {archive.name}')
    with path.open('rb') as f:
        digest = hashlib.file_digest(f, 'sha256').hexdigest()
    if offset != archive.size or digest != archive.digest:
        path.unlink()
        raise ValueError(f'SHA-256 mismatch: {archive.name}')
    return path


def unpack(archives, stage, *, cancelled=None, full=False):
    remaining = MAX_EXPANDED
    for path in archives:
        with ZipFile(path) as z:
            for entry in z.infolist():
                if entry.is_dir() or not entry.filename.startswith('GameSub/'):
                    continue
                # Windows zipfile normalises backslashes before exposing filename.
                # Apply the same checks to the original ZIP name on every platform.
                if entry.orig_filename != entry.filename:
                    raise ValueError(f'Unsafe database path: {entry.orig_filename!r}')
                parts = entry.filename.split('/')
                if any(not part or part in ('.', '..') or ':' in part or '\\' in part
                       or part.endswith(('.', ' ')) or PureWindowsPath(part).is_reserved() for part in parts):
                    raise ValueError(f'Unsafe database path: {entry.filename}')
                if full:
                    # Never extract the player, plugins, scripts, or bundled Python runtime.
                    if parts[1:] not in (['resources.json'], ['engine.json']) and not (
                            parts[1] in ('radio', 'music', 'npc', 'police', 'languages')
                            and entry.filename.endswith(('.sqlite', '.json', '.npy', '.bin'))):
                        continue
                remaining -= entry.file_size
                if remaining < 0:
                    raise ValueError('Database is too large')
                dest = stage.joinpath(*parts)
                dest.parent.mkdir(parents=True, exist_ok=True)
                with z.open(entry) as src, dest.open('xb') as dst:
                    while block := src.read(CHUNK):
                        if cancelled and cancelled():
                            raise InterruptedError()
                        dst.write(block)
    root = stage / 'GameSub'
    if full:
        doc = json.loads((root / 'resources.json').read_text('utf-8'))
        ids = {r['id'] for r in doc['resources']}
        if not {'radio', 'music', 'npc', 'police_unified'} <= ids or not all(
                (root / name).is_file() for name in ('music/mission-lyrics.json', 'police/reset-audio.sqlite',
                    'languages/zh-Hans/music.sqlite', 'languages/zh-Hant/music.sqlite')):
            raise ValueError('Incomplete LocalizationPlus distribution')
    if not (root / 'prepare-needed.txt').is_file() and not (root / 'resources.json').is_file():
        raise ValueError('Missing database manifest or preparation marker')
    return root


def install(parent, version, archives, progress, *, cancelled=None, full=False):
    if full and (version, archives) != full_release():
        raise ValueError('Unsupported full release')
    if not re.fullmatch(r'\d+(?:\.\d+){2,3}', version) or len(archives) != (3 if full else 4):
        raise ValueError('Invalid four-library release')
    target = parent / (f'GameSub-Full-{version}' if full else f'GameSub-{version}')
    if target.exists() or target.is_symlink():
        raise FileExistsError(target)
    cache = parent / '.gamesub-downloads'
    cache.mkdir(exist_ok=True)
    if cache.resolve() != parent.resolve() / cache.name:
        raise ValueError('Linked download cache')
    total = sum(a.size for a in archives)
    done = 0
    files = []
    for a in archives:
        files.append(fetch(a, cache, lambda name, n, size: progress(name, done + n, total)))
        done += a.size
    progress('ZIP', total, total)
    with tempfile.TemporaryDirectory(dir=parent) as tmp:
        with ExitStack() as stack:
            archives = [JoinedZip([stack.enter_context(f.open('rb')) for f in files])] if full else files
            root = unpack(archives, Path(tmp), cancelled=cancelled, full=full)
        if cancelled and cancelled():
            raise InterruptedError()
        if target.exists() or target.is_symlink():
            raise FileExistsError(target)
        root.rename(target)
    for file in files:
        try:
            file.unlink(missing_ok=True)
        except OSError:
            pass  # A locked cache file must not turn a successful install into a failure.
    return target
