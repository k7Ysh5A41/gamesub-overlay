# SPDX-License-Identifier: GPL-3.0-only
import os,sys,json,tempfile,time,shutil,fcntl
from pathlib import Path as P
BASE=P(__file__).resolve().parents[1]
ROOT=P.home()/'.local/share/PengVIn/GameSub'
CFG=P.home()/'.config/PengVIn/GameSub'
SET=CFG/'settings.json'
STATE=ROOT/'state'
CACHE=P.home()/'.cache/PengVIn/GameSub'
MANAGED=ROOT/'databases/2026.12.7'
for d in (CFG,STATE,CACHE):d.mkdir(mode=0o700,parents=True,exist_ok=True)
os.environ.update(OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',PYTHONNOUSERSITE='1',
                  LOCALAPPDATA=str(CACHE),PV_GS_CACHE=str(CACHE),APPDATA=str(CFG),
                  QT_QPA_PLATFORM='offscreen',QT_QUICK_BACKEND='software',QSG_RENDER_LOOP='basic',
                  QML_DISABLE_DISK_CACHE='1')
sys.path[:0]=[str(BASE/'src'),str(BASE/'upstream/gamesub/python')]
from gamesub_overlay.config import Settings,LIBRARIES,LIBRARY_RESOURCES
from gamesub_overlay import i18n
def atomic(p,doc):
    with tempfile.NamedTemporaryFile('w',encoding='utf-8',dir=p.parent,delete=False) as f:
        tmp=P(f.name)
        try:
            json.dump(doc,f,ensure_ascii=False,indent=2)
            f.flush()
            if p.parent!=STATE:os.fsync(f.fileno())
            os.replace(tmp,p)
        finally:tmp.unlink(missing_ok=True)
def read(p):
    try:return json.loads(p.read_text('utf-8'))
    except (ValueError,OSError):return {}
def defaults():
    return Settings(render_height=1440,ui_language='zh-Hans',subtitle_language='',data_dir=str(MANAGED),
                    record_dir=str(ROOT/'recordings'),check_updates=False)
def config():
    if not SET.is_file():return defaults()
    s=Settings.load(SET)
    s.size=max(-1,min(3,int(s.size)))
    s.offset_ms=max(-5000,min(5000,int(s.offset_ms)))
    if s.render_height not in (720,900,1080,1440):s.render_height=1080
    s.hud_opacity=max(10,min(100,int(s.hud_opacity)))
    if not s.data_dir:s.data_dir=str(MANAGED)
    return s
def stamp():
    return tuple(p.stat().st_mtime_ns if p.is_file() else 0 for p in (SET,STATE/'restart',MANAGED/'resources.json'))
def available(folder):
    p=P(folder);rows=read(p/'resources.json').get('resources',[])
    ids={r.get('id') for r in rows if r.get('enabled',True) and (p/r.get('database','')).is_file()}
    return {k for k,v in LIBRARY_RESOURCES.items() if ids.intersection(v)}
def lock(name):
    f=(STATE/name).open('a+b')
    try:fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
    except OSError:
        f.close();raise
    return f

FULL=ROOT/'databases/GameSub-Full-2.2.5.9'
def has_mission(folder):
    root=P(folder)
    rows=read(root/'resources.json').get('resources',[])
    for row in rows:
        if row.get('id')!='music' or not row.get('enabled',True):continue
        if row.get('mission_lyrics') is not None:
            f=row['mission_lyrics']
            return isinstance(f,str) and (root/f).is_file()
        return any((root/p).is_file() for p in ('music/mission-lyrics.json','recognition/music/mission-lyrics.json'))
    return False

def language(s):return s.subtitle_language or s.ui_language or i18n.system_language()
