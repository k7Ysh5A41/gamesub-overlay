# SPDX-License-Identifier: GPL-3.0-only
"""Real software compositing across locales, scene changes and resizes."""
import os,sys,tempfile
from pathlib import Path as P
home=tempfile.TemporaryDirectory()
os.environ['HOME']=home.name
sys.path.insert(0,str(P(__file__).resolve().parents[1]/'tools'))
from common import *
import settings,preview,render
import numpy as np
from PySide6.QtTest import QTest
from PySide6.QtGui import QGuiApplication
from gamesub_overlay import demo,overlay,hudstate,hud_i18n
app=QGuiApplication([])
app.setQuitOnLastWindowClosed(False)
for lang in ('zh-Hans','zh-Hant','en','es'):
    win=overlay.HudWindow(hud_i18n.HudTranslator(lang))
    render.start(win)
    s=defaults();s.libraries=dict.fromkeys(LIBRARIES,True);s.display_mode=2
    state=hudstate.HudState(s)
    try:
        for i,kind in enumerate([*settings.SCENES,'clear']):
            v=demo.sample_state('music' if kind in ('mission','instrumental') else kind,lang) if kind!='clear' else {}
            if kind=='mission':v['music']['lyricsSource']='mission'
            if kind=='instrumental':v['music'].update(instrumental=True,currentIndex=-1,cues=[])
            state.caption,state.music,state.police=v.get('caption'),v.get('music'),v.get('policeStatus')
            win.resize(*((1280,720) if i<3 else (2560,1440)))
            win.set_state(state.snapshot())
            for _ in range(9):
                render.transparent(win)
                QTest.qWait(70)
            frame=render.transparent(win)
            assert frame.hasAlphaChannel() and frame.width()==win.width() and frame.height()==win.height()
            alpha=np.frombuffer(frame.constBits(),np.uint8).reshape(frame.height(),frame.width(),4)[:,:,3]
            n=np.count_nonzero(alpha)
            print(lang,kind,n,flush=True)
            assert win.patched and not win.warnings,win.warnings
            assert n==0 if kind=='clear' else 40<n<alpha.size*.85
    finally:render.dispose(win)
