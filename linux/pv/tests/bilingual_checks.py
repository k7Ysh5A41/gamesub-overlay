# SPDX-License-Identifier: GPL-3.0-only
from pathlib import Path as P
import os,sys,tempfile
h=tempfile.TemporaryDirectory();os.environ['HOME']=h.name
sys.path.insert(0,str(P(__file__).resolve().parents[1]/'tools'))
import settings
from common import *
g=settings.Screen(True)
for lang in ['zh-Hans','zh-Hant','en','es']:
    for mode in (0,1,2):
        atomic(SET,dict(ui_language=lang,display_mode=mode,check_updates=False))
        orig=SET.read_bytes()
        u=settings.App(g);u.change(1)
        assert u.list[0][0]=='pv_dual' and u.get('pv_dual')==(mode==2) and u.s.display_mode==mode
        assert ('display_mode' in [row[0] for row in u.list])==(mode!=2)
        u.render()
        u.save()
        assert SET.read_bytes()==orig
        u.event(('cmd','ok'));u.event(('key','F10',0))
        assert config().display_mode==(0 if mode==2 else 2)
        u=settings.App(g);u.change(1)
        u.event(('mouse',1210,160,1));u.event(('cmd','back'))
        assert config().display_mode==mode
        if mode!=2:
            u=settings.App(g);u.change(1)
            u.event(('key','ArrowDown',0));u.event(('key','ArrowDown',0));u.event(('key','ArrowLeft',0))
            u.save();assert config().display_mode==1-mode
print('PASS: 4 locales, 3 modes, reopen, controller, mouse, keyboard, save/exit')
