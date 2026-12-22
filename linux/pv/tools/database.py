# SPDX-License-Identifier: GPL-3.0-only
"""User-initiated, resumable database setup. No writes to imported media."""
import sys,os,hashlib,subprocess,zipfile,signal
from pathlib import Path as P
sys.path.insert(0,str(P(__file__).resolve().parent))
from common import *
VERSION='2026.12.7'
URL='https://github.com/jimokulou2-ops/gamesub-overlay/releases/download/localizationplus-db-'+VERSION+'/'
INFO={
'radio':('Radio',36241317,'752cbc5989043e1823670ee5f25161eb730424a6d623ffcccd90371cb5705186'),
'music':('Music',50673095,'b8fa55e98699c6a19a0a9612b8650a69946d120b3231d70df1e56ea6a59be3d8'),
'npc':('NPC',83148109,'59e95a3fbc1a602ab12f02780d0c74ffccabf9b3a3e5015f47881e62a3efc991'),
'police':('Police',2003592198,'9b7c8893a8080e6ed0accdd86ebab10e4b767629dffe839b774e8fa066429721')}
NAMES=dict(radio='电台',music='音乐',npc='路人',police='警务')
STATUS=STATE/'database.json'
DL=ROOT/'downloads'
def name(k):return 'LocalizationPlus-Database-'+INFO[k][0]+'-'+VERSION+'.zip'
def status(msg,pct=-1,**kw):atomic(STATUS,dict(message=msg,pct=pct,**kw))
def size(p):return p.stat().st_size if p.is_file() else 0
def check(cond,msg):
    if not cond:raise ValueError(msg)
def fetch(k,label):
    total=INFO[k][1]
    part=DL/(name(k)+'.part')
    check(not part.is_symlink(),'下载位置是链接')
    if size(part)>total:part.unlink()
    if size(part)<total:
        status(label+'连接 GitHub…',0)
        with subprocess.Popen(['/usr/bin/curl','-q','-fsSL','--proto','=https','--connect-timeout','18',
                '--retry','2','--speed-time','70','--speed-limit','500','--max-time','7200',
                '--continue-at','-','--output',str(part),URL+name(k)]) as proc:
            try:
                while proc.poll() is None:
                    n=size(part)
                    status(label+f'下载中   {n/1e6:.1f} / {total/1e6:.1f} MB',int(n*100/total))
                    time.sleep(.45)
            finally:
                if proc.poll() is None:proc.terminate()
            check(proc.returncode==0,label+'下载中断，重试可续传，或导入官方 ZIP')
    return part
def verify(f,k,label):
    n=0;h=hashlib.sha256()
    while chunk:=f.read(4*1024*1024):
        h.update(chunk);n+=len(chunk)
        if n%(32*1024**2)==0:status(label+'校验 SHA-256',int(n*100/INFO[k][1]))
    check((n,h.hexdigest())==INFO[k][1:],label+'文件校验不符，请重新获取 '+name(k))
    f.seek(0)
def publish():
    # Preserve any revisions and paths installed by signed component updates.
    path=MANAGED/'resources.json'
    doc=read(path) if path.exists() else dict(version=1,resources=[])
    check(doc.get('version')==1 and isinstance(doc.get('resources'),list),'本机库目录清单异常，已停止')
    check(not (MANAGED/'.updates/recognition-work').exists(),'请先恢复未完成的指纹更新')
    ids={r['id'] for r in doc['resources']}
    for row in read(BASE/'tools/catalog.json')['resources']:
        if row['id'] not in ids and (MANAGED/row['database']).is_file():
            doc['resources'].append(row)
    if not path.exists() or doc!=read(path):atomic(path,doc)
def extract(f,root,k,label):
    with zipfile.ZipFile(f) as z:
        rows=z.infolist();total=sum(i.file_size for i in rows)
        n=0;reported=-1
        for i in rows:
            path=P(i.filename)
            if path.name.endswith(".md") and len(path.parts)==1:continue
            check(not path.is_absolute() and '..' not in path.parts and path.parts[0]=='GameSub','ZIP 路径无效')
            if i.is_dir():continue
            target=root/path
            target.parent.mkdir(parents=True,exist_ok=True)
            with z.open(i) as src, target.open('xb') as dst:
                while chunk:=src.read(2**20):
                    dst.write(chunk);n+=len(chunk)
                    pct=int(n*100/total)
                    if pct!=reported:status(label+'解压到本机',pct);reported=pct
    out=root/'GameSub'
    if k=='police':
        status(label+'还原警务索引，首次可能需要几分钟')
        from gamesub import prepare_resources as prep
        orig=prep.restore_sqlite
        def restore(payload,scratch,name,spec):
            status(label+'展开并校验  '+P(name).name)
            return orig(payload,scratch,name,spec)
        prep.restore_sqlite=restore
        try:prep.prepare(out)
        finally:prep.restore_sqlite=orig
    row=next(r for r in read(BASE/'tools/catalog.json')['resources'] if r['id'] in LIBRARY_RESOURCES[k])
    check(all((out/p).is_file() for p in (row['database'],row['index'],row['config'],row['subtitles']['default'])),label+'缺少索引或字幕')
    (out/k).rename(MANAGED/k)
    publish()
def run(keys,folder=None):
    guard=lock('database.lock')
    MANAGED.mkdir(parents=True,exist_ok=True);DL.mkdir(parents=True,exist_ok=True)
    check(not MANAGED.is_symlink() and not DL.is_symlink(),'数据库位置是链接')
    for temp in MANAGED.glob('.building-*'):
        if temp.is_dir() and not temp.is_symlink():shutil.rmtree(temp)
    if folder:
        from gamesub_overlay.download import full_release
        if any((folder/part.name).is_file() for part in full_release()[1]) and not any((folder/name(k)).is_file() for k in INFO):
            from components import full
            full(folder);return
        keys=[k for k in INFO if (folder/name(k)).is_file()]
        check(keys,'目录中没有 2026.12.7 的原版 ZIP，请选择包含压缩包的那一层')
    check(keys and all(k in INFO for k in keys),'请先开启至少一个识别库')
    publish()
    for idx,k in enumerate(keys,1):
        if k in available(MANAGED):continue
        check(not (MANAGED/k).exists(),NAMES[k]+'目录已有不完整数据，未覆盖')
        label=f'{idx}/{len(keys)}  {NAMES[k]}  ·  '
        required=(9100 if k=='police' else 450)*1000000
        if not folder:required+=max(0,INFO[k][1]-size(DL/(name(k)+'.part')))
        check(shutil.disk_usage(MANAGED).free>=required,label+f'需要约 {required/1e9:.1f} GB 可用空间')
        p=folder/name(k) if folder else fetch(k,label)
        with p.open('rb') as f:
            try:verify(f,k,label)
            except ValueError:
                if not folder:p.unlink(missing_ok=True)
                raise
            with tempfile.TemporaryDirectory(prefix='.building-',dir=MANAGED) as temp:
                extract(f,P(temp),k,label)
        if not folder:p.unlink(missing_ok=True)
    status('已准备  '+'、'.join(NAMES[k] for k in keys),100,done=True,root=str(MANAGED))
def cancel(*args):raise InterruptedError('已停止，下载进度已保留')
if __name__=='__main__':
    import traceback
    signal.signal(signal.SIGTERM,cancel)
    try:run(sys.argv[1].split(','),P(sys.argv[2]) if len(sys.argv)>2 else None)
    except Exception as exc:
        traceback.print_exc()
        status(str(exc)[:200],error=True);sys.exit(1)
