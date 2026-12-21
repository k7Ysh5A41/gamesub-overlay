"""Install only the official release's HUD, separately from the bundled fallback."""
import hashlib
import json
from pathlib import Path, PureWindowsPath
import re
import tempfile
from urllib.request import Request, build_opener

from . import paths
from .config import settings_dir
from .download import REPO, SecureRedirect
from .updates import version_tuple

API = f'https://api.github.com/repos/{REPO}/'
PREFIX = 'qml/Veyra/overlay/'
LIMIT = 256 * 1024**2


def _read(url, limit):
    req = Request(url, headers={'User-Agent': 'GameSubOverlay'})
    with build_opener(SecureRedirect()).open(req, timeout=45) as r:
        data = r.read(limit + 1)
    if len(data) > limit:
        raise ValueError('HUD response exceeds size limit')
    return data


def directory(commit):
    if not isinstance(commit, str) or not re.fullmatch('[0-9a-f]{40}', commit):
        raise ValueError('Invalid HUD revision')
    return settings_dir() / 'hud-versions' / commit


def _last_hud_change(commit):
    # The bundled worker can be ahead of the stable player while both ship
    # exactly the same overlay. Compare HUD history, not just the release tag.
    directory(commit)  # validate the SHA before including it in the request
    url = API + f'commits?sha={commit}&path={PREFIX.rstrip("/")}&per_page=1'
    changes = json.loads(_read(url, 1024**2))
    if not changes or not re.fullmatch('[0-9a-f]{40}', changes[0]['sha']):
        raise ValueError('Missing HUD revision')
    return changes[0]['sha']


def latest(current):
    release = json.loads(_read(API + 'releases/latest', 2 * 1024**2))
    tag = release['tag_name']
    if release['prerelease'] or release['draft'] or not re.fullmatch(r'v\d+(?:\.\d+){2,3}', tag):
        raise ValueError('Unsupported HUD release')
    if version_tuple(tag) < (2, 2, 5, 9):
        raise ValueError('Incompatible HUD release')
    commit = json.loads(_read(API + 'commits/' + tag, 4 * 1024**2))['sha']
    directory(commit)
    bundled = json.loads((paths.UPSTREAM / 'UPSTREAM.json').read_text('utf-8'))['commit']
    active = current or bundled
    if commit == active or _last_hud_change(commit) == _last_hud_change(active):
        return None
    return tag, commit


def _files(tree):
    if tree.get('truncated'):
        raise ValueError('Incomplete HUD file list')
    total = 0
    for item in tree['tree']:
        if item['type'] != 'blob' or not item['path'].startswith(PREFIX):
            continue
        name = item['path'][len(PREFIX):]
        if not re.fullmatch(r'(?:[\w-]+\.(?:qml|js)|(?:fonts|icons)/[\w.-]+\.(?:ttf|otf|ttc|svg|png|md|txt))', name):
            continue
        if (PureWindowsPath(name).is_reserved() or name.endswith('.') or item['mode'] != '100644'
                or not re.fullmatch('[0-9a-f]{40}', item['sha']) or not 0 <= item['size'] <= LIMIT):
            raise ValueError('Invalid HUD asset')
        total += item['size']
        if total > LIMIT:
            raise ValueError('Oversized HUD')
        yield name, item['sha'], item['size']


def _blob(data):
    return hashlib.sha1(f'blob {len(data)}\0'.encode() + data).hexdigest()


def install(commit):
    from .hud_patch import PATCHES
    dest = directory(commit)
    tree = json.loads(_read(API + 'git/trees/' + commit + '?recursive=1', 16 * 1024**2))
    if tree['sha'] != commit:
        raise ValueError('Unexpected release tree')
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        stage = Path(tmp) / 'hud'
        for name, digest, size in _files(tree):
            local = paths.HUD_DIR / name
            data = local.read_bytes() if local.is_file() and local.stat().st_size == size else b''
            if _blob(data) != digest:
                data = _read(f'https://raw.githubusercontent.com/{REPO}/{commit}/{PREFIX}{name}', size)
            if len(data) != size or _blob(data) != digest:
                raise ValueError(f'Invalid HUD download: {name}')
            target = stage / name
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open('xb') as f:
                f.write(data)
        for name, patch in PATCHES.items():
            _, problems = patch((stage / name).read_text('utf-8'))
            if problems:
                raise ValueError(f'Incompatible HUD: {name}')
        if dest.exists():
            if dest.is_symlink() or not dest.is_dir():
                raise ValueError('Invalid HUD folder')
            # Reuse a prior install only if the entire tree still matches.
            if (set(p.relative_to(dest) for p in dest.rglob('*') if p.is_file()) !=
                    set(p.relative_to(stage) for p in stage.rglob('*') if p.is_file())
                    or any((dest / p.relative_to(stage)).read_bytes() != p.read_bytes()
                           for p in stage.rglob('*') if p.is_file())):
                raise ValueError('HUD cache was modified')
        else:
            stage.rename(dest)
    return dest
