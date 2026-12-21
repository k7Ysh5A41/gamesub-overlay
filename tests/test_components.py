import io
import json
import sqlite3
from zipfile import ZipFile

import pytest

from gamesub_overlay import download, hud_patch, hud_updates, languagepacks
from gamesub_overlay.capture import FileSource
from gamesub_overlay.config import Settings
from gamesub_overlay.hudstate import load_custom_layout
from gamesub_overlay.worker import Worker


def test_extract_only_full_database_across_parts(tmp_path):
    out = io.BytesIO()
    with ZipFile(out, 'w', allowZip64=True) as z:
        with z.open('GameSub/resources.json', 'w', force_zip64=True) as f:
            f.write(json.dumps({'resources': [{'id': k} for k in ['radio', 'npc', 'police_unified', 'music']]}).encode())
        for name in ['music/mission-lyrics.json', 'police/reset-audio.sqlite', 'languages/zh-Hans/music.sqlite',
                     'languages/zh-Hant/music.sqlite', 'radio/index.bin', 'runtime/python.exe',
                     'police/ignored.dll', 'app/unwanted.json', 'ui/Hud.qml']:
            z.writestr('GameSub/' + name, b'payload')
        z.writestr('Veyra.exe', b'executable')
    data = out.getvalue()
    archive = download.JoinedZip([io.BytesIO(b) for b in (data[:92], data[92:-18], data[-18:])])
    root = download.unpack([archive], tmp_path, full=True)
    assert (root / 'radio/index.bin').read_bytes() == b'payload'
    assert (root / 'music/mission-lyrics.json').is_file()
    assert not (root / 'app').exists() and not (root / 'ui').exists()
    assert not list(tmp_path.rglob('*.exe')) and not list(tmp_path.rglob('*.dll'))


def test_full_release_requires_pinned_files(tmp_path):
    version, files = download.full_release()
    assert len(files) == 3 and sum(a.size for a in files) == 5017563153
    with pytest.raises(ValueError, match='Unsupported'):
        download.install(tmp_path, version, files[::-1], lambda *_: None, full=True)


def test_replay_waits_for_last_library_and_can_close_while_waiting(tmp_path):
    import threading
    import time
    import soundfile as sf
    path = tmp_path / 'test.wav'
    sf.write(path, [0.] * 4800, 48000)
    w = Worker.__new__(Worker)
    w._stop = threading.Event()
    w._lock = threading.Condition()
    w.settings = Settings()
    w.ready = False
    w._started = time.monotonic()
    import queue
    w.events = queue.Queue()
    w.source = FileSource(path)
    try:
        w._handle(dict(event='ready', reports_resource_status=True))
        w._handle(dict(event='resource_status', loaded=1, loading=1))
        assert not w.ready and not w.source.finished
        assert w.source.blocks.empty()
        w._handle(dict(event='resource_status', loaded=2, loading=0))
        assert w.ready and w.source.blocks.get(timeout=2).rate == 48000
    finally:
        w.source.close()
    src = FileSource(path)
    src.close()
    assert src.finished


def test_editor_and_layout_validation(tmp_path, monkeypatch):
    monkeypatch.setenv('LOCALAPPDATA', str(tmp_path))
    page = hud_patch.layout_editor()
    assert 'GameSub/ui' not in page.read_text('utf-8')
    assert (page.parent / 'hud-preview/bounds.js').is_file()
    path = tmp_path / 'layout.json'
    modules = {name: dict(x=0, y=0.2, scale=1, width=1.25)
               for name in ('npc', 'dialogue', 'lyrics', 'policeRadio', 'policeStatus')}
    doc = dict(version=1, modules=modules)
    path.write_text(json.dumps(doc))
    assert load_custom_layout(str(path)) == doc
    for bad in ([], {'version': 1, 'modules': 1}, {'version': True, 'modules': modules}):
        path.write_text(json.dumps(bad))
        assert load_custom_layout(str(path)) is None
    for scale in (True, float('nan'), -1, 9999):
        modules['npc']['scale'] = scale
        path.write_text(json.dumps(doc))
        assert load_custom_layout(str(path)) is None


def test_hud_invalid_revision_or_blob_never_activated(tmp_path, monkeypatch):
    monkeypatch.setenv('APPDATA', str(tmp_path))
    with pytest.raises(ValueError):
        hud_updates.directory('../not-a-release')
    revision = 'a' * 40
    tree = {'sha': revision, 'tree': [dict(path=hud_updates.PREFIX + 'Hud.qml', type='blob',
                                          mode='100644', size=3, sha='b' * 40)]}
    monkeypatch.setattr(hud_updates, '_read', lambda url, limit: json.dumps(tree).encode() if
                        url.startswith(hud_updates.API) else b'bad')
    with pytest.raises(ValueError, match='Invalid HUD download'):
        hud_updates.install(revision)
    assert not hud_updates.directory(revision).exists()


def test_traditional_drop_in_matches_audio_metadata(tmp_path):
    folder = tmp_path / 'languages/zh-Hant'
    folder.mkdir(parents=True)
    row = dict(id='npc', revision='release-v5', database='audio.sqlite')
    (tmp_path / 'resources.json').write_text(json.dumps(dict(resources=[row])))
    for file in (tmp_path / 'audio.sqlite', folder / 'npc.sqlite'):
        with sqlite3.connect(file) as db:
            db.execute('CREATE TABLE meta(key TEXT, value TEXT)')
            db.executemany('INSERT INTO meta VALUES (?, ?)', [('resource_id', 'npc'), ('language', 'zh-Hant'),
                                                              ('audio_revision', 'actual-hash')])
    assert languagepacks.libraries_with_language(tmp_path, 'zh-Hant') == {'npc'}
    with sqlite3.connect(tmp_path / 'audio.sqlite') as db:
        db.execute("UPDATE meta SET value='different' WHERE key='audio_revision'")
    assert not languagepacks.libraries_with_language(tmp_path, 'zh-Hant')


def test_player_only_release_does_not_offer_unchanged_hud(tmp_path, monkeypatch):
    bundled, stable, last_change = 'a' * 40, 'b' * 40, 'c' * 40
    monkeypatch.setattr(hud_updates.paths, 'UPSTREAM', tmp_path)
    (tmp_path / 'UPSTREAM.json').write_text(json.dumps({'commit': bundled}))

    def read(url, limit):
        if url.endswith('releases/latest'):
            return json.dumps(dict(tag_name='v2.2.6.1', prerelease=False, draft=False))
        if url.endswith('commits/v2.2.6.1'):
            return json.dumps(dict(sha=stable))
        assert 'path=qml/Veyra/overlay' in url
        return json.dumps([dict(sha=last_change if stable in url else 'c' * 40)])

    monkeypatch.setattr(hud_updates, '_read', read)
    assert hud_updates.latest('') is None
    last_change = 'd' * 40
    assert hud_updates.latest('') == ('v2.2.6.1', stable)
    assert hud_updates.latest(stable) is None
