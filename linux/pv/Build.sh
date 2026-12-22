#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p native-bin
cxx=(g++ -std=c++20 -fPIC -shared -O3 -fvisibility=hidden -Wl,-z,relro,-z,now -pthread)
"${cxx[@]}" upstream/gamesub/native/compat/*.cpp -o native-bin/libgamesub_compat.so -ldl
"${cxx[@]}" upstream/gamesub/native/stream/stream.cpp -o native-bin/libgs_stream_native.so
gcc -std=gnu17 -O2 -fPIC -shared -Wall -Wextra -Werror -fvisibility=hidden -Wl,-z,defs,-z,now,-z,relro src/pv.c -o native-bin/GameSubPV.so -lm
