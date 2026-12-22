# SPDX-License-Identifier: GPL-3.0-only
from pathlib import Path as P
import tempfile,os,time,sys
home=tempfile.TemporaryDirectory()
os.environ['HOME']=home.name
tools=P(__file__).resolve().parents[1]/'tools'
sys.path.insert(0,str(tools))
import common,render
from bridge import *
from gamesub_overlay import hud_patch
from PySide6.QtTest import QTest
from PySide6.QtCore import QObject
app=QGuiApplication([])
app.setQuitOnLastWindowClosed(False)
kind='lyrics'
for disp in [0,2]:
    s=defaults();s.libraries=dict.fromkeys(LIBRARIES,True);s.display_mode=disp;s.music_position='right'
    win=HudWindow(hud_i18n.HudTranslator('zh-Hans'))
    state=HudState(s);start(win)
    try:
        win.resize(2560,1440)
        v=demo.sample_state('music','zh-Hans')
        state.music=v['music'];state.music['cues'][1].update(original='Two different lines',translation='田田田田田田田田田田')
        win.set_state(state.snapshot())
        for i in range(12):
            app.processEvents()
            render.transparent(win)
            QTest.qWait(35)
        frame=render.transparent(win)
        a=np.frombuffer(frame.constBits(),np.uint8).reshape(1440,2560,4)
        bright=(a[:,:,0]>100)&(a[:,:,3]>170)
        rows=np.flatnonzero(bright.any(axis=1))
        clusters=np.split(rows,np.where(np.diff(rows)>3)[0]+1)
        boxes=[]
        for region in clusters:
            if len(region):
                xs=np.flatnonzero(bright[region].any(axis=0))
                boxes.append((int(region[0]),int(xs[0]),int(xs[-1]-xs[0]+1),int(region[-1]-region[0]+1)))
        print(kind,disp,boxes,flush=True)
        assert not win.warnings
        assert 390<=boxes[2][2]<=398 and 33<=boxes[2][3]<=36
        if disp: assert 183<=boxes[3][2]<=191 and 18<=boxes[3][3]<=23
    finally:dispose(win)
