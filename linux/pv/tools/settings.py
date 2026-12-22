#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
import sys,os,subprocess,time,threading,traceback
from pathlib import Path as P
sys.path.insert(0,str(P(__file__).resolve().parent))
from common import *
from options import *
from screen import Screen
from database import STATUS,INFO
os.umask(0o077)
BG=0x0b141f;PANEL=0x121f2f;LINE=0x213344;FG=0xf0f5ff;MUTED=0x99b0c8
TEAL=0x6be4ca;SEL=0x183e45;INK=0x0e282c;YEL=0xffce86
KEY={'Enter':'ok','Space':'ok','Esc':'back','Backspace':'back','ArrowUp':'up','ArrowDown':'down',
     'ArrowLeft':'left','ArrowRight':'right','PageUp':'prev','PageDown':'next','Tab':'next','X':'grid',
     'Q':'prev','E':'next','F10':'save','Y':'filter','Home':'menu'}
def take(v,n=48):return '…'+v[-n:] if len(v)>n else v
def roots():
    home=P.home()
    choices=[home/'Downloads',home/'下载',home,P('/run/media')/home.name,P('/run/media'),P('/mnt'),MANAGED,P('/')]
    return list(dict.fromkeys(p for p in choices if p.is_dir()))
def logs():
    live=read(STATE/'live.json')
    if live and abs(time.time()-live.get('ts',0))<5:return live,True
    return read(STATE/'last.json') or live,False
class App:
    def __init__(self,sc):
        self.sc=sc;self.s=config();self.tab=0;self.sel=0;self.top=0
        # Keep the last single-language choice across restarts. The worker
        # and Windows-compatible HUD still receive the original numeric mode.
        if self.s.display_mode==2:
            prev=read(SET).get('pv_single_mode',0)
            self.s.pv_single_mode=1 if prev==1 else 0
        self.picker=None;self.layout=None;self.db=None;self.preview=None;self.path=None
        self.dirty=0;self.notice='';self.expire=0;self.reset=0;self.run=True;self.redraw=True
        self.plan=None;self.approval=None;self.writing=False
        self.version=read(STATE/'upstream.json').get('tag','')
        self.lang();self.refresh()
        if self.s.check_updates:self.version_check()
    def lang(self):i18n.set_language(self.s.ui_language or i18n.system_language())
    def version_check(self):
        from gamesub_overlay.updates import latest_release,CHECK_EVERY_S
        def work():
            entry=read(STATE/'upstream.json')
            if time.time()-entry.get('date',0)<CHECK_EVERY_S:return
            row=latest_release()
            if row:
                self.version=row[0];atomic(STATE/'upstream.json',dict(date=time.time(),tag=row[0]))
                self.redraw=True
        threading.Thread(target=work,daemon=True).start()
    def tell(self,n,secs=4):self.notice=str(n);self.expire=time.monotonic()+secs;self.redraw=True
    def edit(self):
        self.redraw=True;self.dirty=time.monotonic()+.45
        self.plan=None;self.approval=None
        self.lang();self.refresh()
    def save(self):
        if self.dirty:
            atomic(SET,vars(self.s));self.dirty=0;self.redraw=True
    def refresh(self):
        self.diag,self.live=logs()
        if self.layout:self.list=self.layout.rows(self.s)
        elif not self.picker:self.list=rows(self.s,self.tab,self.diag,self.version)
        if self.tab==4 and self.plan and not self.picker:
            key='!scan-'+self.plan['kind']
            pos=next(i for i,row in enumerate(self.list) if row[0]==key)+1
            self.list[pos:pos]=offers(self.plan)
        self.sel=max(0,min(len(self.list)-1,self.sel));self.top=max(0,min(self.top,self.sel))
        self.top=max(self.top,self.sel-6)
    def get(self,k):
        if self.layout:return self.layout.get(self.s,k)
        if k=='pv_dual':return self.s.display_mode==2
        if k in LIBS:return self.s.libraries[k]
        if k.startswith('rgb'):return resolve(self.s.caption_color).getRgb()[int(k[-1])]
        return getattr(self.s,k)
    def adjust(self,n,fast=False):
        k,_,opts=self.list[self.sel]
        if k.startswith('@'):return
        if k.startswith('!'):
            if n==0:self.action(k)
            return
        old=self.get(k);n=n or 1
        if isinstance(opts,dict):
            keys=list(opts)
            v=keys[((keys.index(old) if old in keys else 0)+n)%len(keys)]
        else:
            a,b,step,_=opts;v=max(a,min(b,old+n*step*(10 if fast else 1)))
        if self.layout:self.layout.set(self.s,k,v)
        elif k=='pv_dual':
            if v:
                self.s.pv_single_mode=1 if self.s.display_mode==1 else 0
                self.s.display_mode=2
            else:
                self.s.display_mode=getattr(self.s,'pv_single_mode',0)
        elif k in LIBS:self.s.libraries[k]=v
        elif k.startswith('rgb'):
            rgb=list(resolve(self.s.caption_color).getRgb()[:3]);rgb[int(k[-1])]=v
            self.s.caption_color='#%02X%02X%02X'%tuple(rgb)
        else:setattr(self.s,k,v)
        if k=='police_status_position':self.s.police_position=v
        if k=='check_updates' and v:self.version_check()
        self.edit()
    def change(self,n):
        self.layout=None;self.sel=self.top=0;self.tab=n%len(TABS);self.redraw=True;self.refresh()
    def action(self,k):
        if k.startswith('!scan-'):
            self.plan=None
            self.component('scan',k[6:])
        elif k=='!full':
            if not has_mission(FULL) and not self.confirm(k,loc('Full data only')):return
            self.component('full')
        elif k=='!builtin':
            self.s.hud_revision='';self.edit();self.save()
        elif k=='!recover' or k.startswith('!apply-'):
            s=self.s
            if k=='!recover':
                kind,rid,token='recover','-','-'
            else:
                doc=self.plan
                if not doc or (s.data_dir,language(s),s.hud_revision)!=(doc['target'],doc['lang'],doc['hud']):
                    self.plan=None;raise ValueError('数据库、语言或 HUD 已切换，请重新检查')
                rid=k[7:];kind=doc['kind'];token=doc['entries'][rid]['selection']
                if kind!='hud' and P(s.data_dir) not in (MANAGED,FULL):
                    raise ValueError('外部数据库只读，请切回本机库')
            question=loc('HUD code from Veyra') if kind=='hud' else loc('Select again to install')+'   '+rid
            if not self.confirm(k,question):return
            self.component('apply',kind,rid,token,s.data_dir,language(s),s.hud_revision)
        elif k=='!edit':
            from layout import Control
            self.layout=Control(self.s);self.sel=self.top=0;self.refresh()
        elif k=='!show':self.preview=self.layout.demo()
        elif k=='!fetch':self.begin()
        elif k in ('!layout','!import','!external','!rec','!export','!parts'):
            self.prev=(self.sel,self.top);self.picker=k;self.browse(None)
        elif k=='!clear':self.s.custom_layout='';self.edit()
        elif k=='!local':self.s.data_dir=str(MANAGED);self.edit()
        elif k=='!restart':self.save();(STATE/'restart').touch();self.tell(loc('Restart recognition'))
        elif k.startswith('!demo'):self.preview=1 if k=='!demo2' else 0;self.redraw=True
        elif k=='!reset':
            if time.monotonic()<self.reset:self.reset=0;self.s=defaults();self.edit();self.tell(loc('Saved'))
            else:self.reset=time.monotonic()+4;self.tell(loc('Reset now'))
        elif k=='!exit':self.save();self.run=False
    def browse(self,p):
        if p is None:
            items=[('go',str(q),q) for q in roots()]
        else:
            items=[]
            if self.picker!='!layout':items.append(('use',loc('Choose this folder'),p))
            items.append(('go','..   '+loc('Parent folder'),p.parent if p!=p.parent else None))
            for q in sorted(p.iterdir(),key=lambda a:a.name.casefold()):
                if q.is_dir():items.append(('go',q.name,q))
                elif self.picker=='!layout' and q.suffix.lower()=='.json':items.append(('file',q.name,q))
        self.path=p;self.list=items;self.sel=self.top=0;self.redraw=True
    def close_picker(self):
        self.picker=None;self.sel,self.top=self.prev;self.refresh();self.redraw=True
    def choose(self):
        act,_,q=self.list[self.sel]
        if act=='go':self.browse(q);return
        kind=self.picker
        if kind=='!export':
            import zipfile,json
            self.save()
            fn='PV-GameSub-'+time.strftime('%Y%m%d-%H%M%S')+'.zip'
            with zipfile.ZipFile(q/fn,'x',compression=zipfile.ZIP_DEFLATED) as out:
                for name in ('bridge.log','live.json','last.json','database.json','database.log','settings-error.log'):
                    p=STATE/name
                    if p.is_file() and not p.is_symlink():
                        with p.open('rb') as f:
                            f.seek(max(0,p.stat().st_size-400000));out.writestr(name,f.read())
                out.writestr('options.json',json.dumps({k:v for k,v in vars(self.s).items() if k not in ('record_dir','data_dir','custom_layout','game_processes')},indent=2))
            self.close_picker();self.tell(fn);return
        if kind=='!external':
            if not available(q) and available(q/'GameSub'):q=q/'GameSub'
            if not available(q):raise ValueError(loc('Choose the folder containing resources.json'))
            self.s.data_dir=str(q)
        if kind=='!layout':
            from gamesub_overlay.hudstate import load_custom_layout
            value=load_custom_layout(str(q))
            if not value:raise ValueError('GameSub hud-layout.json v1')
            path=CFG/'hud-layout.json';atomic(path,value);self.s.custom_layout=str(path)
        if kind=='!rec':
            if not os.access(q,os.W_OK):raise PermissionError(str(q))
            self.s.record_dir=str(q)
        self.close_picker()
        if kind=='!import':self.begin(q)
        elif kind=='!parts':self.component('full',str(q))
        else:self.edit()
    def confirm(self,key,message):
        now=time.monotonic()
        if self.approval and self.approval[0]==key and self.approval[1]>now:
            self.approval=None;return True
        self.approval=(key,now+6)
        self.tell(message+'   ·   A',6)
        return False
    def component(self,action,*args):
        self.save()
        self.launch_task([sys.executable,'-I','-B','-u',str(BASE/'tools/components.py'),action,*args],action=='apply')
    def begin(self,folder=None):
        self.save()
        keys=','.join(k for k in LIBRARIES if self.s.libraries[k])
        args=[sys.executable,'-I','-B','-u',str(BASE/'tools/database.py'),keys]
        if folder:args.append(str(folder))
        self.launch_task(args)
    def launch_task(self,args,writing=False):
        self.writing=writing
        self.started=time.monotonic();STATUS.unlink(missing_ok=True)
        with (STATE/'database.log').open('w') as f:self.db=subprocess.Popen(args,stdout=f,stderr=f,start_new_session=True)
        self.redraw=True;self.expire=0
    def check_db(self):
        if self.db and self.db.poll() is not None:
            d=read(STATUS)
            if self.db.returncode==0 and d.get('done'):
                if 'entries' in d:
                    self.plan=d
                    self.refresh()
                    if d['entries'] and self.tab==4:
                        trigger='!scan-'+d['kind']
                        self.sel=next(i for i,row in enumerate(self.list) if row[0]==trigger)+1
                        self.top=max(0,self.sel-1)
                else:
                    if 'root' in d:self.s.data_dir=d['root']
                    if 'hud_revision' in d:self.s.hud_revision=d['hud_revision']
                    self.edit();self.save()
                    if self.writing:(STATE/'restart').touch()
            self.writing=False
            self.db=None;self.refresh();self.tell(d.get('message','请检查 database.log'),9)
    def stop(self):
        if self.db and self.db.poll() is None:
            if self.writing:
                self.tell(loc('Writing data'));return
            import signal
            try:os.killpg(self.db.pid,signal.SIGTERM)
            except ProcessLookupError:pass
            try:self.db.wait(4)
            except subprocess.TimeoutExpired:
                try:os.killpg(self.db.pid,signal.SIGKILL)
                except ProcessLookupError:pass
                self.db.wait()
        self.check_db()
    def event(self,e):
        if e[0]=='redraw':self.redraw=True;return
        if e[0]=='key':
            cmd=KEY.get(e[1])
            if e[2] and cmd not in ['up','down','left','right']:return
        elif e[0]=='wheel':cmd='up' if e[1]>0 else 'down'
        elif e[0]=='cmd':cmd=e[1]
        elif e[0]=='mouse':
            _,x,y,b=e
            if b==3:cmd='back'
            elif b!=1:return
            elif self.db:cmd='back' if y>637 else None
            elif self.preview is not None:cmd='back' if y>620 or y<74 else ('left' if x<640 else 'right')
            elif y>644:cmd='back' if self.picker or self.layout or x>1060 else ('grid' if x>770 else 'next')
            elif x<280 and not self.picker and 139<=y<139+len(TABS)*60:self.change((y-139)//60);return
            elif 140<=y<546 and x>286:
                i=(y-140)//58+self.top
                if i>=len(self.list):return
                self.sel=i;cmd='ok' if self.picker or self.list[i][0].startswith('!') or x<908 else ('left' if x<1057 else 'right')
            else:return
        else:return
        if not cmd:return
        self.redraw=True;self.expire=0
        if cmd!='ok':self.approval=None
        if cmd=='exit' and not self.writing:self.run=False;return
        if self.db:
            if cmd=='back':self.stop()
            return
        if self.preview is not None:
            if cmd in ('ok','back','grid','save'):self.preview=None
            elif cmd in ('next','right','down','prev','left','up'):
                self.preview=(self.preview+(1 if cmd in ('next','right','down') else -1))%len(SCENES)
            return
        if cmd in ('down','up'):
            self.sel=(self.sel+(1 if cmd=='down' else -1))%len(self.list)
        elif self.picker:
            if cmd=='back':self.close_picker()
            elif cmd in ('ok','right'):self.choose()
            elif cmd=='left':
                if self.path:self.browse(self.path.parent if self.path.parent!=self.path else None)
                else:self.close_picker()
            elif cmd in ('pgup','pgdown'):self.sel+=7 if cmd=='pgdown' else -7
        elif cmd=='back' and self.layout:self.layout=None;self.sel=4;self.top=0
        elif cmd in ('next','prev','menu'):self.change(self.tab+(-1 if cmd=='prev' else 1))
        elif cmd=='grid':self.preview=self.layout.demo() if self.layout else {2:1}.get(self.tab,0)
        elif cmd=='filter':self.change(4)
        elif cmd in ('back','save'):self.save();self.run=False
        elif cmd in ('ok','right','left','pgup','pgdown'):
            self.adjust(0 if cmd=='ok' else (-1 if cmd in ('left','pgup') else 1),cmd in ('pgup','pgdown'))
        self.refresh()
    def render(self):
        g=self.sc;self.redraw=False
        g.rect(0,0,1280,720,BG)
        if self.preview is not None:
            try:
                import preview
                kind=list(SCENES)[self.preview]
                for i in range(8):g.rect(0,90*i,1280,90,0x273751-i*0x020304)
                g.center(430,308,420,'G A M E S U B    /    '+loc(SCENES[kind]),23,0x66829f)
                g.center(340,354,600,'‹    '+loc('Preview')+'    ›      B  '+loc('Back'),19,MUTED)
                preview.paint(g,self.s,kind)
                g.output();return
            except Exception as ex:
                traceback.print_exc();self.preview=None;self.tell(ex)
        g.rect(0,0,278,720,0x101c2b)
        for i,h in enumerate((15,26,39,25,13)):g.rect(32+8*i,58-h//2,5,h,TEAL,2)
        g.text(84,34,'GameSub',31,FG,186,True)
        g.text(34,90,'PENGVIN     /     1.1.4',15,MUTED,215,True)
        for i,n in enumerate(TABS):
            y=139+i*60
            if i==self.tab:g.rect(17,y,245,51,SEL,11);g.rect(17,y+13,4,25,TEAL,2)
            col=TEAL if i==self.tab else MUTED
            g.text(35,y+14,f'{i+1:02d}',16,col,34,True);g.text(76,y+9,loc(n),21,col,180,i==self.tab)
        g.rect(32,588,9,9,TEAL if self.live else MUTED,5)
        g.text(52,575,'PV   '+loc('Live' if self.live else ('Last session' if self.diag else 'Not connected')),18,FG,212)
        g.text(32,607,'APU     /     '+(str(self.diag.get('channels',0))+' ch' if self.diag else 'PCM'),16,MUTED,214)
        title=loc(TABS[self.tab]) if not self.picker else loc('Select')
        g.text(319,23,title,33,FG,730,True)
        g.text(1130,39,('…' if self.dirty else '✓  '+loc('Saved')),17,TEAL,130,True)
        hint=loc('Local audio only' if self.tab==0 else 'No downloads during gameplay' if self.tab==4 else 'Applies to the PV overlay only')
        if self.s.custom_layout and self.tab in (1,2,3):hint=loc('Custom layout overrides preset positions')
        if self.layout:hint=loc('Adjusting values enables a custom layout')
        if self.picker:hint=take(str(self.path or '/'),83)
        if self.tab==4 and not self.picker:
            want=[k for k in LIBS if self.s.libraries[k] and k not in available(MANAGED)]
            if self.s.data_dir==str(MANAGED):hint='2026.12.7    /    '+loc('Get enabled databases')+f'    {sum(INFO[k][1] for k in want)/1e6:.1f} MB'
            else:hint=take(self.s.data_dir,76)
        if self.tab==1 and not self.picker and not self.layout:
            hint=loc('Lyrics, police radio, NPCs and radio')
            if self.s.display_mode==2 and language(self.s)=='en':
                hint=loc('Select a translation language for bilingual subtitles.')
        if self.tab==5:hint=str(STATE/'bridge.log')
        g.text(321,84,hint,18,MUTED,908)
        for i,(k,label,opts) in enumerate(self.list[self.top:self.top+7]):
            y=140+58*i;selected=i+self.top==self.sel
            g.rect(315,y,916,52,SEL if selected else PANEL,9)
            if selected:g.rect(315,y+10,4,32,TEAL,2)
            g.text(339,y+9,label if self.picker else loc(label),21,FG if selected or not k.startswith('@') else MUTED,810 if self.picker else 465,selected)
            if self.picker:g.text(1181,y+3,'›',27,TEAL);continue
            if isinstance(opts,str):
                if opts=='›':g.text(1181,y+4,'›',27,TEAL if selected else MUTED)
                else:g.text(799,y+10,take(opts,37),18,TEAL if selected else MUTED,407)
                continue
            val=self.get(k)
            txt=loc(opts.get(val,str(val))) if isinstance(opts,dict) else str(val)+opts[3]
            if k in LIBS:
                g.text(710,y+12,loc('Ready' if k in available(self.s.data_dir) else 'Not installed'),16,MUTED,186)
            if k=='caption_color' or k.startswith('rgb'):g.rect(856,y+14,35,24,resolve(self.s.caption_color).rgb()&0xffffff,6)
            if selected:g.text(924,y+1,'‹',31,TEAL);g.text(1191,y+1,'›',31,TEAL)
            g.center(943,y+10,245,txt,20,TEAL if selected or (opts==ON and val) else MUTED)
        if len(self.list)>7:
            g.rect(1244,140,4,400,LINE,2);g.rect(1244,140+int(400*self.top/len(self.list)),4,int(400*7/len(self.list)),TEAL,2)
        k,label,opts=self.list[self.sel]
        helptext=loc(HELP.get(k,'')) or (opts if isinstance(opts,str) and len(opts)>1 else '')
        if self.picker:helptext=loc(HELP.get(self.picker,'Select'))
        elif k.startswith('!apply-') and self.plan:
            helptext=loc('HUD code from Veyra' if self.plan['kind']=='hud' else 'Launch after closing PV')
        elif k=='!full' and has_mission(FULL):helptext=str(FULL)
        if not helptext:helptext='PV    /    '+loc(label)
        note=time.monotonic()<self.expire
        g.text(321,574,self.notice if note else helptext,18,YEL if note else MUTED,900)
        g.text(321,604,f'{self.sel+1:02d}   /   {len(self.list):02d}',15,MUTED)
        if self.db:
            d=read(STATUS);pct=d.get('pct',-1)
            g.rect(302,544,945,101,PANEL,10)
            g.text(321,554,d.get('message','…'),20,FG,778)
            g.text(1131,554,f'{pct}%' if pct>=0 else f'{int(time.monotonic()-self.started)} s',20,TEAL)
            g.rect(321,607,886,6,LINE,3)
            if pct>0:g.rect(321,607,int(886*min(pct,100)/100),6,TEAL,3)
        g.rect(0,653,1280,67,0x162638)
        keys=[('LB   RB',loc('Tabs')),('←   →',loc('Adjust')),('A',loc('Select')),('X',loc('Preview')),('B',loc('Back' if self.picker or self.layout else 'Exit'))]
        if self.db:keys=[] if self.writing else [('B',loc('Cancel'))]
        if self.db and self.writing:g.text(320,672,loc('Writing data'),18,TEAL,850)
        for i,(key,word) in enumerate(keys):
            x=(31,314,594,824,1066)[i];w=82 if i<2 else 38
            g.rect(x,671,w,32,LINE,8);g.center(x,673,w,key,18,TEAL);g.text(x+w+13,670,word,19,FG,158)
        g.output()
def main():
    guard=lock('settings.lock')
    shot='--shot' in sys.argv
    g=Screen(shot);app=App(g)
    if shot:
        if len(sys.argv)>3:app.change(int(sys.argv[3]))
        if len(sys.argv)>4:app.preview=int(sys.argv[4])
        app.render();g.save(g.sf,os.fsencode(sys.argv[2]));return
    then=0
    try:
        while app.run:
            now=time.monotonic()
            try:
                for ev in g.events():app.event(ev)
                if app.dirty and now>app.dirty:app.save()
                app.check_db()
                if now>then and app.preview is None:app.refresh();app.redraw=True;then=now+(.4 if app.db else 1)
                if app.redraw:app.render()
            except Exception as ex:
                traceback.print_exc();app.tell(ex);time.sleep(.15)
            time.sleep(.016)
    finally:app.stop();app.save();g.quit()
if __name__=='__main__':
    try:main()
    except Exception:
        with (STATE/'settings-error.log').open('w') as f:traceback.print_exc(file=f)
        raise
