# SPDX-License-Identifier: GPL-3.0-only
"""Exercise settings and previews with instrumented buttons in a disposable home."""
import os,tempfile,sys
from pathlib import Path
home=tempfile.TemporaryDirectory()
os.environ.update(HOME=home.name,SDL_VIDEODRIVER='dummy')
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
import settings as g
from common import *
from gamesub_overlay.hudstate import load_custom_layout
sc=g.Screen(True)
a=g.App(sc)
def button(name):
    a.event(('cmd',name))
    a.render()
for t in range(7):
    a.change(t);a.render()
    for _ in range(len(a.list)):button('down')
a.change(0);button('down');button('right');a.save()
assert config().mix==1
a.change(1);assert a.list[0][0]=='pv_dual';button('right');assert a.s.display_mode==2
a.change(3)
for _ in range(4):button('down')
button('ok');assert a.layout
button('down');button('right');button('down');button('right')
a.save();assert load_custom_layout(config().custom_layout)['modules']['npc']['x']==.26
button('grid');assert a.preview==2
for _ in range(5):button('right');assert a.preview is not None
button('back');button('back');assert not a.layout and a.run
a.change(4);button('down');button('ok');assert a.picker;button('back');assert not a.picker
a.change(6)
for _ in range(4):button('right')
a.change(5);button('save');assert not a.run
print('settings, input, JSON, 6 HUD previews, languages OK')
if '--sdl' in sys.argv:
    g2=g.Screen(False);g.App(g2).render();g2.quit()
    print('SDL renderer OK')
