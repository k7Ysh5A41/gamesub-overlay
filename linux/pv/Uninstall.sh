#!/usr/bin/bash
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"
exec /usr/bin/python3 -I -B tools/install.py --remove
