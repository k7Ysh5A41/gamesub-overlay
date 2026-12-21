"""Copy the GameSub recognition backend, native sources and HUD from upstream, unmodified.

Usage:
    python scripts/sync_upstream.py                 # latest main of the default upstream
    python scripts/sync_upstream.py --ref <commit>  # pin a specific commit
    python scripts/sync_upstream.py --source <local checkout>

Everything under upstream/ is replaced wholesale and must never be edited by hand:
our own code lives in src/ and adapts to upstream instead of patching it.
"""

import argparse
import json
from pathlib import Path
import tarfile
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / 'upstream'
DEFAULT_REPO = 'https://github.com/liusihang/Veyra-LocalizationPlus.git'

# upstream path -> destination below upstream/
MAPPING = {
    'scripts/gamesub': 'gamesub',      # python/ backend, native/ C++, tests/, upstream tooling
    'qml/Veyra/overlay': 'hud',        # Qt Quick HUD (Hud.qml entry, fonts, layout editor)
    'LICENSE': 'LICENSE',
}


def git(*args, cwd=None):
    return subprocess.run(['git', *args], cwd=cwd, check=True, text=True,
                          capture_output=True).stdout.strip()


def stage(source, ref, dest, repo):
    # Export tracked blobs for the recorded commit. Local build products, edits
    # and ignored data in a developer's checkout must never be vendored.
    with tempfile.TemporaryFile() as archive:
        subprocess.run(['git', 'archive', '--format=tar', ref, '--', *MAPPING],
                       cwd=source, stdout=archive, check=True)
        archive.seek(0)
        with tarfile.open(fileobj=archive) as tar:
            for entry in tar:
                if not (entry.isfile() or entry.isdir()):
                    raise SystemExit(f'Unsupported upstream entry: {entry.name}')
                tar.extract(entry, dest, filter='data')
    for name, local in MAPPING.items():
        if name != local:
            (dest / name).rename(dest / local)
    (dest / 'scripts').rmdir()
    (dest / 'qml/Veyra').rmdir()
    (dest / 'qml').rmdir()
    for required in ('hud/Hud.qml', 'hud/HudLanguage.js', 'gamesub/python/gamesub/veyra_worker.py', 'LICENSE'):
        if not (dest / required).is_file():
            raise SystemExit(f'Incomplete upstream snapshot: {required}')
    files = sum(p.is_file() for p in dest.rglob('*'))
    info = dict(
        repository=repo,
        commit=ref,
        commit_date=git('log', '-1', '--format=%cI', ref, cwd=source),
        subject=git('log', '-1', '--format=%s', ref, cwd=source),
        mapping=MAPPING,
        files=files,
    )
    (dest / 'UPSTREAM.json').write_text(json.dumps(info, ensure_ascii=False, indent=2) + '\n', 'utf-8')
    return files


def copy(source, ref, repo):
    if git('status', '--porcelain', '--', 'upstream', cwd=ROOT):
        raise SystemExit('Commit or move changes under upstream/ before syncing')
    # Assemble on the same volume before moving the current snapshot out of the way.
    with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
        dest, backup = Path(tmp) / 'new', Path(tmp) / 'previous'
        files = stage(source, ref, dest, repo)
        if DEST.exists():
            DEST.rename(backup)
        try:
            dest.rename(DEST)
        except OSError:
            if backup.exists():
                backup.rename(DEST)
            raise
    print(f'upstream/ <- {ref[:12]} ({files} files)')


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--repo', default=DEFAULT_REPO)
    p.add_argument('--ref', help='upstream revision (default main, or HEAD for --source)')
    p.add_argument('--source', type=Path, help='use an existing local checkout instead of cloning')
    a = p.parse_args()
    if a.source:
        ref = git('rev-parse', '--verify', '--end-of-options', (a.ref or 'HEAD') + '^{commit}', cwd=a.source)
        copy(a.source.resolve(), ref, a.repo)
        return
    with tempfile.TemporaryDirectory() as tmp:
        checkout = Path(tmp) / 'src'
        git('clone', '--quiet', '--filter=blob:none', '--no-checkout', a.repo, str(checkout))
        ref = git('rev-parse', '--verify', '--end-of-options', (a.ref or 'main') + '^{commit}', cwd=checkout)
        copy(checkout, ref, a.repo)


if __name__ == '__main__':
    main()
