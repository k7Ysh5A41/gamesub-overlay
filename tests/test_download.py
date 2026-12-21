from hashlib import sha256
from io import BytesIO
from zipfile import ZipFile, ZipInfo

import pytest

from gamesub_overlay import download


def catalog():
    tag = 'localizationplus-db-1.0.0'
    assets = []
    notes = []
    for lib in download.LIBRARIES:
        name = f'LocalizationPlus-Database-{lib}-1.0.0.zip'
        digest = sha256(lib.encode()).hexdigest()
        notes.append(f'{digest}  {name}')
        assets.append(dict(name=name, size=len(lib), digest='sha256:' + digest))
    return dict(tag_name=tag, body='\r\n'.join(notes), assets=assets)


def test_release_needs_complete_consistent_checksums():
    data = catalog()
    version, archives = download.release([dict(tag_name='v2.2.5.9'), data])
    assert version == '1.0.0' and len(archives) == 4
    data['assets'][0]['digest'] = 'sha256:' + '0' * 64
    with pytest.raises(ValueError, match='Conflicting'):
        download.release([data])
    data['assets'].pop(0)
    with pytest.raises(ValueError, match='Invalid'):
        download.release([data])


@pytest.mark.parametrize('status', [200, 206])
def test_resume_or_restart(tmp_path, monkeypatch, status):
    _, files = download.release([catalog()])
    item = files[0]
    cache = tmp_path / item.digest
    cache.write_bytes(b'Ra')

    class Opener:
        def open(self, req, timeout):
            assert req.get_header('Range') == 'bytes=2-'
            r = BytesIO(b'dio' if status == 206 else b'Radio')
            r.status = status
            r.headers = {'Content-Range': 'bytes 2-4/5'}
            return r

    monkeypatch.setattr(download, 'build_opener', lambda *_: Opener())
    assert download.fetch(item, tmp_path, lambda *_: None).read_bytes() == b'Radio'
    cache.write_bytes(b'wrong')
    with pytest.raises(ValueError, match='SHA-256'):
        download.fetch(item, tmp_path, lambda *_: None)
    assert not cache.exists()


@pytest.mark.parametrize('path', ['../outside', 'foo\\bar', 'foo:stream', 'NUL.txt', 'foo./file'])
def test_reject_unsafe_member(tmp_path, path):
    archive = tmp_path / 'bad.zip'
    with ZipFile(archive, 'w') as z:
        # Bypass ZipInfo's platform-dependent normalisation when writing the fixture.
        entry = ZipInfo()
        entry.filename = 'GameSub/' + path
        z.writestr(entry, 'bad')
    with ZipFile(archive) as z:
        assert z.infolist()[0].orig_filename == 'GameSub/' + path
    with pytest.raises(ValueError, match='Unsafe'):
        download.unpack([archive], tmp_path / 'stage')


def test_install_beside_active_and_no_overwrite(tmp_path):
    cache = tmp_path / '.gamesub-downloads'
    cache.mkdir()
    active = tmp_path / 'GameSub'
    active.mkdir()
    (active / 'resources.json').write_bytes(b'old')
    files = []
    for name in ('radio/track', 'music/track', 'npc/track', 'prepare-needed.txt'):
        out = BytesIO()
        with ZipFile(out, 'w') as z:
            z.writestr('GameSub/' + name, 'data')
        data = out.getvalue()
        digest = sha256(data).hexdigest()
        (cache / digest).write_bytes(data)
        files.append(download.Archive(name, '', len(data), digest))
    root = download.install(tmp_path, '1.0.0', files, lambda *_: None)
    assert (root / 'radio/track').read_bytes() == b'data'
    assert (active / 'resources.json').read_bytes() == b'old'
    with pytest.raises(FileExistsError):
        download.install(tmp_path, '1.0.0', files, lambda *_: None)
