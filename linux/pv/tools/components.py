# SPDX-License-Identifier: GPL-3.0-only
"""Optional user-initiated components for the SteamOS port."""
import sys,signal,hashlib,json,traceback
from pathlib import Path as P
sys.path.insert(0,str(P(__file__).resolve().parent))
from common import *
from database import status,check,cancel
from gamesub_overlay import download,hud_updates,resource_client

def full(folder=None):
    version,parts=download.full_release()
    parent=FULL.parent
    parent.mkdir(parents=True,exist_ok=True)
    check(not FULL.is_symlink() and not parent.is_symlink(),'完整库目录是链接')
    if not FULL.exists():
        free=shutil.disk_usage(parent).free
        check(free>=(9 if folder else 14)*1024**3,'完整库需要约 9 GiB 导入空间或 14 GiB 下载空间')
        if folder:
            from contextlib import ExitStack
            with ExitStack() as stack,tempfile.TemporaryDirectory(dir=parent) as t:
                streams=[]
                for i,a in enumerate(parts,1):
                    status(f'核对完整库分卷 {i} / 3 的 SHA-256')
                    src=folder/a.name
                    check(src.is_file() and src.stat().st_size==a.size,'缺少或大小不符  '+a.name)
                    f=stack.enter_context(src.open('rb'))
                    check(hashlib.file_digest(f,'sha256').hexdigest()==a.digest,'分卷校验失败  '+a.name)
                    streams.append(f)
                status('正在提取四库与剧情歌词')
                stage=download.unpack([download.JoinedZip(streams)],P(t),full=True)
                check(not FULL.exists() and not FULL.is_symlink(),'完整库目录已被占用')
                stage.rename(FULL)
        else:
            last=0.
            def progress(name,n,total):
                nonlocal last
                now=time.monotonic()
                if name=='ZIP':status('正在提取四库与剧情歌词')
                elif now-last>=.4 or n==total:
                    last=now
                    status(f'完整库  {n/1024**3:.2f} / {total/1024**3:.2f} GiB',n*100//total)
            check(download.install(parent,version,parts,progress,full=True)==FULL,'完整库目录不匹配')
    check(available(FULL)==set(LIBRARIES) and has_mission(FULL),'完整库文件不全，已保留原库')
    status('完整库与剧情歌词已就绪',100,done=True,root=str(FULL))

def scan(kind,s):
    status('正在检查上游版本')
    if kind=='hud':
        offer=hud_updates.latest(s.hud_revision)
        entries={'hud':dict(mode='available',tag=offer[0],selection=offer[1]) if offer else dict(mode='current')}
    else:
        check(s.manifest().is_file(),'请先准备数据库')
        entries=resource_client.update_data(P(s.data_dir),kind,language(s)).get('resources',{})
    status('已检查，选择可用项目可查看安装确认' if entries else '此语言或版本暂无更新记录',
           100,done=True,kind=kind,entries=entries,lang=language(s),target=s.data_dir,hud=s.hud_revision)

def apply(kind,s,rid,token):
    # The worker must release its memory maps before files are exchanged.
    try:bridge=lock('bridge.lock')
    except BlockingIOError:raise ValueError('请先退出 PV，再安装更新')
    with bridge:
        return apply_locked(kind,s,rid,token)

def apply_locked(kind,s,rid,token):
    if kind=='hud':
        status('正在核对上游 HUD 文件与适配')
        offer=hud_updates.latest(s.hud_revision)
        check(offer and offer[1]==token and rid=='hud','HUD 版本已变化，请重新检查')
        hud_updates.install(token)
        status('正在检查新 HUD 的透明画布')
        import preview
        from screen import Screen
        screen=Screen(True)
        s.hud_revision=token
        for scene in ('radio','npc','police','music','mission','instrumental'):
            preview.paint(screen,s,scene)
        status('新版 HUD 已通过预览',100,done=True,hud_revision=token)
        return
    root=P(s.data_dir)
    check(root in (MANAGED,FULL) and root.resolve()==root and s.manifest().is_file(),
          '外部数据库只读，请先切到本机标准库或完整库')
    if kind=='recover':
        from gamesub.resource_updates import recover
        status('正在核对未完成的指纹更新')
        status('已恢复指纹库' if recover(root) else '没有需要恢复的更新',100,done=True)
        return
    status('正在更新 '+rid+'，请保持设置窗口开启')
    result=resource_client.update_data(root,kind,language(s),resource=rid,selection=token)
    row=result.get('resources',{}).get(rid,{})
    check(row.get('mode') in ('baseline','patch','current'),row.get('detail') or '更新未能应用，请重新检查')
    status(rid+' 已更新',100,done=True)

def run(action,*args):
    with lock('database.lock'):
        return task(action,*args)

def task(action,*args):
    s=config()
    if action=='full':
        signal.signal(signal.SIGTERM,cancel)
        full(P(args[0]) if args else None)
        return
    if action=='scan' and len(args)==1 and args[0] in ('subtitles','recognition','hud'):
        scan(args[0],s)
        return
    check(action=='apply' and len(args)==6,'更新参数无效')
    kind,rid,token,root,lang,hud=args
    check(kind in ('subtitles','recognition','hud','recover'),'无效的组件')
    check((s.data_dir,language(s),s.hud_revision)==(root,lang,hud),'数据库或语言已切换，请重新检查')
    apply(kind,s,rid,token)

if __name__=='__main__':
    try:run(*sys.argv[1:])
    except Exception as exc:
        traceback.print_exc()
        status(str(exc)[:220],error=True);sys.exit(1)
