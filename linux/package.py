# SPDX-License-Identifier: GPL-3.0-only
"""Build the offline SteamOS installer in a temporary directory. Linux x86-64, Python 3.11+."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib
import zipfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
OUT = ROOT / 'dist'


def stage(work):
    # Include only versioned sources. Do not copy a developer's data or build products.
    files = subprocess.check_output(
        ['git', 'ls-files', '-z', '--', 'src', 'upstream', 'translations',
         'linux/pv', 'LICENSE', 'NOTICE.md'], cwd=ROOT)
    for name in files.decode('utf-8').split('\0'):
        if not name:
            continue
        src = ROOT / name
        target = work / name.removeprefix('linux/pv/')
        if src.is_symlink() or target.exists() or not src.resolve().is_relative_to(ROOT):
            raise ValueError(name)
        target.parent.mkdir(exist_ok=True, parents=True)
        shutil.copy2(src, target)
    subprocess.run(['patch', '--batch', '--forward', '--fuzz=0', '--no-backup-if-mismatch',
                    '-p1', '-i', HERE / 'port.patch'], cwd=work, check=True)
    cmd = work / 'Download-DB.cmd'
    cmd.write_bytes(cmd.read_text(encoding='utf-8').replace('\n', '\r\n').encode('utf-8'))


def build(work, cache):
    stage(work)
    version = (HERE / 'VERSION').read_text().strip()
    if not re.fullmatch(r'\d+\.\d+\.\d+', version) or tomllib.loads(
            (work / 'mod.toml').read_text())['version'] != version:
        raise ValueError('VERSION and mod.toml do not agree')
    subprocess.run(['bash', 'Build.sh'], cwd=work, check=True)
    options = ['--cache', cache.resolve()] if cache else []
    subprocess.run([sys.executable, '-IB', 'tools/build_runtime.py', *options], cwd=work, check=True)
    names = sorted(str(p.relative_to(work)) for p in work.rglob('*') if p.is_file())
    (work / 'manifest.json').write_text(json.dumps(dict.fromkeys(names)))
    subprocess.run([sys.executable, '-IB', 'tools/rebuild_manifest.py'], cwd=work, check=True)
    subprocess.run(['bash', 'Install.sh', '--verify'], cwd=work, check=True)
    name = f'PV-GameSub-{version}-linux-x86_64.zip'
    dest = work.parent / name
    with zipfile.ZipFile(dest, 'w') as archive:
        for path in [*names, 'manifest.json']:
            file = work / path
            info = zipfile.ZipInfo('PV-GameSub/' + path, (2026, 12, 22, 0, 0, 0))
            mode = 0o755 if file.suffix in ('.sh', '.desktop') else 0o644
            info.external_attr = (0o100000 | mode) << 16
            info.compress_type = zipfile.ZIP_STORED if path == 'runtime.zip' else zipfile.ZIP_DEFLATED
            with file.open('rb') as src, archive.open(info, 'w') as out:
                shutil.copyfileobj(src, out, 1024 * 1024)
    with dest.open('rb') as stream:
        checksum = hashlib.file_digest(stream, 'sha256').hexdigest() + '  ' + name + '\n'
    dest.replace(OUT / name)
    (OUT / (name + '.sha256')).write_text(checksum, encoding='ascii')
    print(checksum, end='')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cache', type=Path, help='directory for verified dependency archives')
    args = parser.parse_args()
    OUT.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=OUT) as root:
        build(Path(root) / 'PV-GameSub', args.cache)
