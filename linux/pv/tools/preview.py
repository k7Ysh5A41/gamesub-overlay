# SPDX-License-Identifier: GPL-3.0-only
import ctypes as C
from screen import bind,V,D
from common import *
from gamesub_overlay import demo,hud_i18n,hud_style
from gamesub_overlay.hudstate import HudState
from gamesub_overlay.overlay import HudWindow
from PySide6.QtGui import QGuiApplication,QImage
from PySide6.QtTest import QTest
from render import transparent,dispose,start
app=None
def paint(sc,s,kind):
    global app
    if not app:app=QGuiApplication([]);app.setQuitOnLastWindowClosed(False)
    lang=language(s)
    win=HudWindow(hud_i18n.HudTranslator(lang,s.data_dir),hud_style.CaptionStyle(s.caption_color,s.size),s.hud_revision)
    try:
        win.resize(1280,720);start(win)
        st=HudState(s)
        if lang=='en' or lang not in ('zh-Hans','zh-Hant'):st.force_original=True
        v=demo.sample_state('music' if kind in ('mission','instrumental') else kind,lang)
        if kind=='mission':v['music']['lyricsSource']='mission'
        if kind=='instrumental':v['music'].update(instrumental=True,currentIndex=-1,cues=[])
        st.caption,st.music,st.police=v.get('caption'),v.get('music'),v.get('policeStatus')
        data=st.snapshot()
        for k in LIBRARIES:data[k+'Enabled']=True
        win.set_state(data)
        for _ in range(6):
            transparent(win)
            QTest.qWait(80)
        im=transparent(win).convertToFormat(QImage.Format_ARGB32_Premultiplied)
        if not win.patched or win.warnings or not win.has_content or win.revision!=s.hud_revision:
            raise ValueError('HUD: '+(win.patch_problem or ' '.join(win.warnings[:2]) or '未显示'))
        if im.width()!=1280 or im.height()!=720:raise ValueError(f'{kind} HUD 未能渲染 {im.width()}×{im.height()}')
        import numpy as np
        alpha=np.frombuffer(im.constBits(),np.uint8).reshape(720,1280,4)[:,:,3]
        if not alpha.any() or alpha.all():raise ValueError(f'{kind} HUD 透明画布异常')
        cr=C.CDLL('libcairo.so.2')
        raw=(C.c_uint8*im.sizeInBytes()).from_buffer(im.bits())
        surface=bind(cr,'cairo_image_surface_create_for_data',V,V,*([C.c_int]*4))(raw,0,1280,720,im.bytesPerLine())
        bind(cr,'cairo_set_source_surface',None,V,V,D,D)(sc.c,surface,0,0)
        bind(cr,'cairo_paint_with_alpha',None,V,D)(sc.c,s.hud_opacity/100)
        sc.colour(0)
        bind(cr,'cairo_surface_destroy',None,V)(surface)
    finally:dispose(win)
