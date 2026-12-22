#!/bin/bash
# Test the exact ZIP before publishing it, using only disposable home directories.
set -euo pipefail
cd "$(dirname "$0")/../dist"
version=$(cat ../linux/VERSION)
file="PV-GameSub-$version-linux-x86_64.zip"
sha256sum -c "$file.sha256"
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
export TMPDIR="$work" HOME="$work/home" SDL_VIDEODRIVER=dummy OPENBLAS_NUM_THREADS=1
mkdir -p "$HOME"
unzip -q "$file" -d "$work"
cd "$work/PV-GameSub"
bash Install.sh --verify
/usr/bin/python3 -IB tests/install_checks.py
unzip -q runtime.zip
chmod +x python/bin/python3.12
python/bin/python3.12 -IB tools/check.py
python/bin/python3.12 -IB tests/settings_checks.py --sdl
for test in runtime apu bilingual lyrics alpha; do
    python/bin/python3.12 -IB "tests/${test}_checks.py"
done
bash tests/run.sh
bash tests/run.sh mixed
