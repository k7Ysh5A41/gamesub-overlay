"""Use the bundled LocalizationPlus updater in a separate, windowless process."""

import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

from . import paths

OFFER = 'https://raw.githubusercontent.com/liusihang/Veyra-LocalizationPlus/gamesub-updates/manifest.json'


def update_data(root: Path, kind: str, language: str, *, resource=None, selection=None):
    """Fetch a fresh catalogue on install. Upstream rejects a changed selection."""
    if kind not in ('recognition', 'subtitles'):
        raise ValueError(kind)
    args = ['install' if resource else 'check', '--kind', kind, '--resources', str(root / 'resources.json')]
    if resource:
        if not re.fullmatch('[0-9a-f]{64}', selection or ''):
            raise ValueError('Missing update selection')
        args.extend(['--resource', resource, '--selection', selection])
    if kind == 'subtitles':
        args.extend(['--locale', language])
    python, extra = paths.background_python()
    proc = subprocess.run([python, '-X', 'utf8', '-m', 'gamesub_overlay.resource_client', *args],
                          capture_output=True, encoding='utf-8', errors='replace',
                          env={**os.environ, **extra}, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    if not proc.stdout.strip():
        raise RuntimeError(proc.stderr.strip()[-500:] or 'No response from the updater')
    result = json.loads(proc.stdout)
    if result.get('api') != 1 or result.get('kind') != kind or result.get('status') == 'error':
        raise RuntimeError(result.get('detail', 'Invalid update response'))
    return result


def main():
    sys.path.insert(0, str(paths.BACKEND))
    from gamesub import data_updates, update_manager
    if 'recognition' not in sys.argv[1:]:
        return data_updates.main()

    # The upstream signature verifier defaults to the embeddable runtime's DLL name.
    # Our uv CPython ships the same OpenSSL API under DLLs/. Only adapt this child.
    from functools import partial
    from ctypes.util import find_library
    if os.name == 'nt':
        crypto = Path(sys.base_prefix) / 'DLLs' / 'libcrypto-3-x64.dll'
    else:
        crypto = find_library('crypto')
    if crypto:
        update_manager.verify = partial(update_manager.verify, crypto=crypto)

    with tempfile.TemporaryDirectory() as tmp:
        offer = Path(tmp) / 'offer.json'
        with update_manager.get(OFFER) as stream:
            offer.write_bytes(stream.read(update_manager.MAX_MANIFEST + 1))
        return data_updates.main([*sys.argv[1:], '--offer', str(offer)])


if __name__ == '__main__':
    raise SystemExit(main())
