# SPDX-License-Identifier: GPL-3.0-only
"""Install native GameSub for one user. Commit Steam's VDF last."""
import os,sys,shlex,platform,ctypes,subprocess,tempfile,shutil,hashlib,fcntl,json,zipfile,tomllib
from pathlib import Path as P
BASE=P(__file__).resolve().parents[1]
sys.path.insert(0,str(BASE/'tools'))
import steam
from steam import check
HOME=P.home()
ROOT=HOME/'.local/share/PengVIn/GameSub'
DEST=ROOT/'program'
STATE=ROOT/'state'
REC=ROOT/'install.json'
TITLE='PV GameSub 字幕设置'
NAME='GameSubPV'
APP=DEST/'Start.sh'
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def modpath():
    cfg=P(os.environ.get('XDG_CONFIG_HOME') or HOME/'.config')/'PengVIn/config.toml'
    data=P(os.environ.get('XDG_DATA_HOME') or HOME/'.local/share')/'PengVIn'
    profile=None;override=None
    script=HOME/'.local/share/PengVIn/native-r3/launch.sh'
    if script.is_file():
        for line in script.read_text('utf-8-sig').splitlines():
            if 'pengvin' not in line or 'run' not in line:continue
            try:args=shlex.split(line,comments=True)
            except ValueError:continue
            if args[:1]==['exec']:args=args[1:]
            if len(args)<3 or P(args[0]).name!='pengvin' or args[1]!='run':continue
            for i,item in enumerate(args[:-1]):
                val=args[i+1]
                if item=='--config' and val.startswith('/') and '$' not in val:cfg=P(val)
                elif item=='--profile':profile=val
                elif item=='--set' and val.startswith('title.mods='):override=val.split('=',1)[1].strip("\"'")
    doc=tomllib.loads(cfg.read_text('utf-8-sig')) if cfg.exists() else {}
    title=doc.get('title',{})
    per=doc.get('profile',{}).get(profile,{}).get('title',{})
    path=P(os.environ.get('PV_MODS_DIR') or override or per.get('mods') or title.get('mods') or data/'mods').expanduser()
    check(path.is_absolute() and '$' not in str(path),'请将 PV_MODS_DIR 设置为当前 PV mods 的绝对路径')
    return path.resolve()/NAME
def verify():
    files=json.loads((BASE/'manifest.json').read_text())
    for rel,digest in files.items():
        p=BASE/rel
        check(p.is_file() and not p.is_symlink() and p.resolve().is_relative_to(BASE) and sha(p)==digest,'文件校验失败  '+rel)
    check({'runtime.zip','mod.toml','native-bin/GameSubPV.so','tools/bridge.py','Start.sh'}<=set(files),'安装清单不完整')
    return files
def stage(dest,mod,files):
    check(shutil.disk_usage(ROOT).free>960*1024**2,'安装需要 960 MiB 本机可用空间')
    for n in files:
        if n=='runtime.zip':continue
        (dest/n).parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(BASE/n,dest/n)
    with zipfile.ZipFile(BASE/'runtime.zip') as z:
        for entry in z.infolist():
            rel=P(entry.filename)
            check(not rel.is_absolute() and '..' not in rel.parts and rel.parts[0]=='python','无效的运行库路径')
            z.extract(entry,dest)
    for fname in ('python/bin/python3.12','Start.sh','Build.sh','Uninstall.sh'):
        (dest/fname).chmod(0o755)
    (dest/'.pv-gamesub').write_text('GameSubPV 1\n')
    for n in ('mod.toml','native-bin/GameSubPV.so'):shutil.copyfile(dest/n,mod/P(n).name)
    print('正在检查 QML、声音识别库和设置窗口…',flush=True)
    env={k:v for k,v in os.environ.items() if k not in ('LD_PRELOAD','LD_LIBRARY_PATH','PYTHONPATH','PYTHONHOME','QT_PLUGIN_PATH','QML2_IMPORT_PATH','QT_QPA_PLATFORM_PLUGIN_PATH')}
    subprocess.run([str(dest/'python/bin/python3.12'),'-I','-B',str(dest/'tools/check.py')],check=True,env=env,cwd=dest,timeout=70)
def locked(p):
    f=p.open('a+b')
    try:fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
    except BlockingIOError:raise RuntimeError('请先关闭 PV、字幕设置与数据库任务')
    return f
def install(remove):
    check(platform.machine()=='x86_64','需要 x86_64 SteamOS')
    check(os.geteuid()!=0,'请使用当前桌面用户运行，无需 sudo')
    steam.closed();steam.account()
    check(not ROOT.is_symlink() and not STATE.is_symlink(),'目标路径异常')
    STATE.mkdir(mode=0o700,parents=True,exist_ok=True)
    locks=[locked(STATE/k) for k in ('setup.lock','settings.lock','bridge.lock','database.lock')]
    for f in P('/proc').glob('[0-9]*/comm'):
        try:
            if f.stat().st_uid==os.getuid() and f.read_text().strip().lower()=='pengvin':raise RuntimeError('请先关闭 PV')
        except (OSError,UnicodeError):pass
    old=json.loads(REC.read_text()) if REC.is_file() else {}
    m=P(old['mod']) if old and remove else modpath()
    check(m.name==NAME and m.is_absolute() and not m.is_symlink(),'无效的插件路径')
    if old:check(old['mod']==str(m),'PV 插件目录已变更，请先卸载旧版再安装')
    check(not DEST.is_symlink() and (not DEST.exists() or (old and (DEST/'.pv-gamesub').is_file())),'程序位置不是本安装器创建的目录')
    if m.exists():
        check(m.is_dir() and old and {i.name for i in m.iterdir()}==set(old['files']) and
              all(not (m/k).is_symlink() and sha(m/k)==v for k,v in old['files'].items()),
              'GameSubPV 有外部文件或已被修改，已停止，请先移走该文件夹')
    if remove and not old:
        steam.update(APP,TITLE,True);print('没有检测到已安装的 GameSub。');return
    if not remove:files=verify()
    m.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.pvgs-',dir=ROOT) as a,tempfile.TemporaryDirectory(prefix='.pvgs-',dir=m.parent) as b:
        work=P(a);mw=P(b)
        if not remove:
            (work/'new').mkdir();(mw/'new').mkdir()
            stage(work/'new',mw/'new',files)
            record=dict(mod=str(m),files={p.name:sha(p) for p in (mw/'new').iterdir()})
            (work/'record').write_text(json.dumps(record,ensure_ascii=False))
        changes=[]
        def mv(src,dst):
            src.rename(dst);changes.append((dst,src))
        try:
            for p,target in ((DEST,work/'old'),(m,mw/'old'),(REC,work/'previous')):
                if p.exists():mv(p,target)
            if not remove:
                mv(work/'new',DEST);mv(mw/'new',m);mv(work/'record',REC)
            steam.update(APP,TITLE,remove)
        except BaseException:
            for src,dst in reversed(changes):src.rename(dst)
            raise
    if remove:print('已移除插件和本账号的入口，保留个人设置、诊断、录音及数据库。')
    else:
        print(('已升级到 PV GameSub 1.1.4' if old else '安装完成')+'\n'+str(m)+'\n返回游戏模式 → 非 Steam 游戏 → '+TITLE)
        print('设置与数据库已保留。' if old else '首次使用请进入「数据库」下载或导入所需的库。')
if __name__=='__main__':
    os.umask(0o077)
    try:
        if sys.argv[1:]==['--verify']:verify();print('文件校验通过')
        elif sys.argv[1:] in ([],['--remove']):install(bool(sys.argv[1:]))
        else:raise ValueError('未知参数')
    except Exception as e:sys.exit('操作未完成  '+str(e))
