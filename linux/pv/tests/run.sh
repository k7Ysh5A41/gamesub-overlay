#!/bin/bash
set -eu
cd "$(dirname "$0")/.."
export HOME=$(mktemp -d)
echo "test home $HOME"
export PYTHONPATH=$PWD/tools:$PWD/src:$PWD/upstream/gamesub/python OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
app="$HOME/.local/share/PengVIn/GameSub"
mkdir -p "$app"
ln -s "$PWD" "$app/program"
gcc -O2 tests/host.c -ldl -o "$HOME/host"
python/bin/python3.12 tests/signal_test.py "$HOME/signal"
cd "$HOME"
./host "$app/program/native-bin/GameSubPV.so" signal/played.pcm "$@"
cat "$app/state/last.json"
"$app/program/python/bin/python3.12" -IB - "$app/state/last.json" <<'PYTEST'
import sys,json
d=json.load(open(sys.argv[1]))
assert d['ready'] and d['audio'] and d['music_hits']>0 and d['uploads']>2 and not d['error'], d
PYTEST
