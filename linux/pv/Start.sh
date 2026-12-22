#!/usr/bin/bash
set -e
cd "$(dirname "$(readlink -f "$0")")"
unset LD_LIBRARY_PATH PYTHONPATH PYTHONHOME LD_PRELOAD QT_PLUGIN_PATH QML2_IMPORT_PATH QT_QPA_PLATFORM_PLUGIN_PATH
export PYTHONDONTWRITEBYTECODE=1
exec ./python/bin/python3.12 -I -B tools/settings.py "$@"
