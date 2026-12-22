# SPDX-License-Identifier: GPL-3.0-only
"""Exercise an unpacked Linux release with an isolated user and Steam library."""
import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path


def run(package, previous, home):
    data = home / '.local/share'
    steam = data / 'Steam/userdata/1001/config'
    steam.mkdir(parents=True)
    vdf = steam / 'shortcuts.vdf'
    original = b'\x00shortcuts\0\x000\0\x01AppName\0Another game\0\x08\x08\x08'
    vdf.write_bytes(original)
    config = home / '.config/PengVIn/config.toml'
    config.parent.mkdir(parents=True)
    mods = data / 'PV custom mods'
    config.write_text('[title]\nmods = ' + json.dumps(str(mods)) + '\n')
    mod = mods / 'GameSubPV'
    base = data / 'PengVIn/GameSub'
    program = base / 'program'
    record = base / 'install.json'
    env = dict(HOME=str(home), PATH='/usr/bin:/bin', LANG='C.UTF-8',
               XDG_CONFIG_HOME=str(home / '.config'), XDG_DATA_HOME=str(data),
               SDL_VIDEODRIVER='dummy', OPENBLAS_NUM_THREADS='1')

    def invoke(*args, root=package, refused=False):
        result = subprocess.run(['bash', 'Install.sh', *args], cwd=root, env=env,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                encoding='utf-8', timeout=140)
        if (result.returncode != 0) != refused:
            raise AssertionError(result.stdout)
        print(result.stdout, end='', flush=True)

    invoke('--verify')
    invoke(root=previous)
    installed = vdf.read_bytes()
    assert b'Another game' in installed
    assert installed.count(b'GameSub/program/Start.sh') == 1
    assert (program / '.pv-gamesub').read_text() == 'GameSubPV 1\n'
    settings = config.parent / 'GameSub/settings.json'
    state = [settings, base / 'databases/test/file', base / 'recordings/sample.wav']
    for p in state:
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(b'{"display_mode":2}')
    foreign = mod / 'private.txt'
    foreign.write_bytes(b'preserve')
    before = record.read_bytes()
    invoke(refused=True)
    assert foreign.read_bytes() == b'preserve' and record.read_bytes() == before
    foreign.unlink()
    original_mod = (mod / 'mod.toml').read_bytes()
    (mod / 'mod.toml').write_bytes(b'# locally modified')
    invoke(refused=True)
    assert (mod / 'mod.toml').read_bytes() == b'# locally modified'
    (mod / 'mod.toml').write_bytes(original_mod)
    assert vdf.read_bytes() == installed
    invoke()
    assert vdf.read_bytes() == installed
    assert (mod / 'mod.toml').read_bytes() == (package / 'mod.toml').read_bytes()
    assert (program / 'tools/pv_output.py').is_file()
    assert (program / 'tools/apu.py').is_file()
    assert os.access(program / 'Start.sh', os.X_OK)
    metadata = json.loads(record.read_bytes())
    assert metadata['mod'] == str(mod)
    assert set(metadata['files']) == {'mod.toml', 'GameSubPV.so'}
    for name, digest in metadata['files'].items():
        assert hashlib.sha256((mod / name).read_bytes()).hexdigest() == digest
    # Exercise rollback after files have been staged but before Steam can be updated.
    vdf.write_bytes(b'invalid')
    invoke('--remove', refused=True)
    assert record.is_file() and mod.is_dir() and program.is_dir()
    assert vdf.read_bytes() == b'invalid'
    vdf.write_bytes(installed)
    invoke('--remove')
    assert vdf.read_bytes() == original
    assert not any(p.exists() for p in (mod, program, record))
    assert all(p.read_bytes() == b'{"display_mode":2}' for p in state)
    print('PASS install, local modifications, upgrade, single Steam entry, rollback, uninstall and personal data preservation')


if __name__ == '__main__':
    package = Path(sys.argv[1]).resolve() if len(sys.argv) >= 2 else Path(__file__).resolve().parents[1]
    previous = Path(sys.argv[2]).resolve() if len(sys.argv) >= 3 else package
    with tempfile.TemporaryDirectory(prefix='gs home ') as tmp:
        run(package, previous, Path(tmp))
