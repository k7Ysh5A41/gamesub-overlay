# SPDX-License-Identifier: GPL-3.0-only
import sys,ctypes as c
from pathlib import Path as P
sys.path.insert(0,str(P(__file__).resolve().parent))
from common import *
import settings,preview
import scipy.signal,soundfile,numpy,zstandard
from gamesub import prepare_resources
for path in [*list((BASE/'native-bin').glob('*.so')),'libsqlite3.so.0','libopus.so.0','libSDL2-2.0.so.0']:
    c.CDLL(str(path))
g=settings.Screen(True)
g.rect(0,0,1280,720,0x123456)
preview.paint(g,defaults(),'radio')
