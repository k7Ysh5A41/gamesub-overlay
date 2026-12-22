# SPDX-License-Identifier: GPL-3.0-only
"""Offscreen QML -> PV canvas. Audio comes only from the parent PV playback stream or its APU tap."""
import os,sys,socket,mmap,struct,threading,time,queue,signal,tempfile,traceback,logging
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import *
from logging.handlers import RotatingFileHandler
os.umask(0o077)
logging.basicConfig(level=logging.INFO,format='%(asctime)s %(message)s',
                    handlers=[RotatingFileHandler(STATE/'bridge.log',maxBytes=300000,backupCount=1)])
log=logging.info
class Audio:
    def __init__(self,link):
        self.link=link
        self.stop=threading.Event()
        self.credit=True
        self.ready=threading.Event();self.ready.set()
        self.desktop=(1920,1080)
        self.source=None
        self.warmup=self.counter=self.peak=self.drops=self.last=0
        self.format=(48000,3)
        self.mode=0;self.mixer=None
        self.active=False
        self.output=None
        self.input_name='waiting'
        self.last_output=0
        self.last_stamp=0
        self.output_blocks=0
        self.output_valid=0
        self.queue_drops=self.prebuffer_drops=0;self.worker_ready=False
        self.output_error=''
        self.draw=(0,0,0)
        self.channel_peaks=[0.,0.,0.]
        self.error=''
        threading.Thread(target=self._recv,daemon=True).start()
    def set_output(self,enabled):
        if enabled and self.output is None:
            try:
                from pv_output import OutputTap
                tap=OutputTap(os.getppid())
                tap.start()
                self.output=tap
                self.output_error=''
            except Exception as exc:
                self.output_error=type(exc).__name__
                logging.exception('PV playback tap unavailable')
        if not enabled and self.output is not None:
            old,self.output=self.output,None
            old.stop()
            self.last_output=0
    def _drain(self,now):
        tap=self.output
        if tap is not None and self.active:
            try:
                for pcm,pts in tap.read():
                    if tap is not self.output or not self.active:break
                    if pcm.shape!=(480,3) or not np.isfinite(pcm).all():continue
                    self.output_blocks+=1
                    peaks=np.max(np.abs(pcm),axis=0)
                    audible=max(peaks)>0.0001
                    if audible:
                        self.output_valid+=1
                        self.channel_peaks=[max(p,float(q)) for p,q in zip(self.channel_peaks,peaks)]
                    if not audible and now-self.last_output>250000:continue
                    self.last_output=now
                    self._emit(pcm,pts,'PV PipeWire')
            except Exception as exc:
                self.output_error=type(exc).__name__
                logging.exception('PV playback tap')
                self.set_output(False)
        if self.mixer is not None:
            for pcm,t in self.mixer.read(now):
                if self.last_output and now-self.last_output<=250000:continue
                self._emit(pcm,t,'APU')
    def _emit(self,arr,pts,origin):
        src=self.source
        if not self.active or src is None:return
        if pts<=self.last_stamp:return
        if self.input_name!=origin:
            self.input_name=origin
            log('recognition input=%s',origin)
        self.last=time.monotonic()
        self.last_stamp=pts
        if self.mode==1:arr=arr[:,:2].copy()
        if self.mode==2:arr=arr[:,2:3].copy()
        self.peak=max(float(np.max(np.abs(arr))),self.peak*.95)
        self.counter+=1
        if src.recording and self.counter%200==0:
            try:free=shutil.disk_usage(self.record_path).free
            except OSError:free=0
            if free<512*1024**2:
                src.stop_recording();self.error='WAV 已停止，磁盘空间不足'
        if src.blocks.qsize()>40:
            if self.worker_ready:self.queue_drops+=1
            else:self.prebuffer_drops+=1
            try:src.blocks.get_nowait()
            except queue.Empty:pass
        try:src._emit(Block(arr,48000,pts))
        except (RuntimeError,OSError) as e:
            src.stop_recording();self.error='WAV: '+str(e);logging.exception('record')
    def _recv(self):
        import select
        try:
            while not self.stop.is_set():
                now=time.monotonic_ns()//1000
                if not hasattr(self,'next_drain') or now>=self.next_drain:
                    self.next_drain=now+2500
                    self._drain(now)
                if not select.select([self.link],[],[],.005 if self.output or (self.mixer and self.mixer.clock is not None) else .05)[0]:
                    continue
                packet=self.link.recv(16500)
                if not packet:break
                if packet==b'K':self.credit=True;self.ready.set();continue
                if len(packet)==12 and packet[:1]==b'V':
                    self.desktop=struct.unpack_from('<II',packet,4);continue
                if len(packet)==20 and packet[:1]==b'D':
                    _,sent,draws,failed,self.drops=struct.unpack('<5I',packet)
                    self.draw=(sent,draws,failed)
                    continue
                if len(packet)<=24:continue
                tag,sid,ch,drops,pts=struct.unpack_from('<IIIIQ',packet)
                if tag!=80 or ch not in (1,2) or (len(packet)-24)%(4*ch):continue
                self.drops=drops
                if not self.active or self.source is None:
                    self.warmup+=1;continue
                # Drain callbacks without summing preloaded voices while
                # receiving verified presentation audio.
                if self.last_output and now-self.last_output<250000:continue
                if self.mixer is None:self.mixer=Mixer()
                arr=np.frombuffer(packet,dtype='<f4',offset=24).reshape(-1,ch)
                # Drain stale packets after interpreter startup rather than
                # repeatedly resetting the mixer's clock on the queued tail.
                if now-pts>220000:
                    self.warmup+=1
                    continue
                self.mixer.push(sid,arr,pts)
        except (BrokenPipeError,ConnectionResetError):pass
        except BaseException:logging.exception('receive')
        finally:self.stop.set()
    def send(self,rect):
        self.ready.clear();self.credit=False
        try:self.link.sendall(struct.pack('<7I',*rect))
        except (BrokenPipeError,ConnectionResetError):self.stop.set()

# Drain the socket before loading Qt, NumPy and the matcher. Until a source is
# configured, only record the input format and keep no stale recognition PCM.
if __name__=='__main__':
    guard=lock("bridge.lock")
    link=socket.socket(fileno=3)
    os.set_inheritable(3,False);os.set_inheritable(4,False)
    audio=Audio(link)
    signal.signal(signal.SIGTERM,lambda *args:audio.stop.set())

from gamesub_overlay.capture import Block, _Source, clock_us
from gamesub_overlay.hudstate import HudState,load_custom_layout
from gamesub_overlay.worker import Worker
from gamesub_overlay import hud_i18n, hud_style, demo
from gamesub_overlay.overlay import HudWindow
from gamesub_overlay.languagepacks import installed_pack,libraries_with_language
from PySide6.QtGui import QGuiApplication,QImage,QColor,QPainter,QFont
from PySide6.QtCore import Qt,QRect
import numpy as np
from apu import Mixer
from render import transparent,dispose,start

def pack_canvas(image,opacity,fit):
    tw,th=image.width(),image.height()
    # Qt's native premultiplied ARGB stores alpha in the high 8 bits.
    # Find the tight bounds in that format. Only unpremultiply the visible
    # crop. The full-screen 1440p buffer stays owned by QQuickRenderControl.
    if image.format()!=QImage.Format_ARGB32_Premultiplied:
        image=image.convertToFormat(QImage.Format_ARGB32_Premultiplied)
    stride=image.bytesPerLine()//4
    argb=np.frombuffer(image.constBits(),np.uint32).reshape(th,stride)[:,:tw]
    rows=np.flatnonzero(argb.max(axis=1)>>24)
    if not len(rows):return None
    y,bottom=int(rows[0]),int(rows[-1])+1
    cols=np.flatnonzero(argb[y:bottom].max(axis=0)>>24)
    x,right=int(cols[0]),int(cols[-1])+1
    if right-x>2048:
        # Preserve the original RGBA resampling for very wide multi-panel HUDs.
        raw=image.convertToFormat(QImage.Format_RGBA8888)
        th=max(1,round(th*2048/tw));tw=2048
        raw=raw.scaled(tw,th,Qt.IgnoreAspectRatio,Qt.SmoothTransformation)
        rgba=np.frombuffer(raw.constBits(),np.uint8).reshape(th,tw,4)
        rows=np.flatnonzero(rgba[:,:,3].any(axis=1))
        if not len(rows):return None
        y,bottom=int(rows[0]),int(rows[-1])+1
        x,right=0,tw
        box=raw.copy(x,y,tw,bottom-y)
    else:
        box=image.copy(x,y,right-x,bottom-y).convertToFormat(QImage.Format_RGBA8888)
    if opacity!=100:
        alpha=np.frombuffer(box.bits(),np.uint8)[3::4]
        alpha[:]=(alpha.astype('uint16')*opacity//100).astype('uint8')
    rect=(right-x,bottom-y,x,y,tw,th,int(fit))
    return rect,bytes(box.constBits())

class Engine:
    def __init__(self,audio,buf):
        self.retry=None;self.restarts=0;self.a=audio;self.buf=buf;self.win=None;self.worker=None;self.last_image=None
        self.music_hits=self.police_lines=self.police_status=self.captions=self.gaps=0
        self.song_paints=self.police_paints=0
        self.probe_at=0
        self.paint_count=self.paint_sum=self.paint_max=self.last_push=0
        self.upload_gaps=[0,0,0,0]
        self.seq=-1;self.hit=0;self.source=None;self.sig=None;self.config=None
        self.active='';self.issue='';self.till=0;self.latest=0;self.lastpoll=0;self.screen=None
        self.next_report=0;self.stamp=None;self.note='';self.painted=None;self.frames=0;self.demo=0;self.rev=-1
    def say(self,msg,seconds=4):
        self.note=msg;self.till=time.monotonic()+seconds
        log('%s',msg)
    def close(self):
        self.retry=None
        self.a.active=False
        self.a.worker_ready=False
        self.a.set_output(False)
        self.a.error=""
        self.loaded=0;self.loading=0
        if self.source:self.source.close()
        self.a.source=self.source=None
        if self.worker:self.worker.close();self.worker=None
    def configure(self,s,fmt,first):
        self.close()
        self.issue='';self.note='';self.active='';self.hit=0;self.rev=-1;self.demo=0;self.music_hits=0;self.reported_audio=False;self.music_ok=False;self.next_wait=time.monotonic()+18
        self.config=s;self.sig=fmt;self.screen=None;self.painted=None
        if self.win is not None:dispose(self.win);self.win=None
        lang=s.subtitle_language or s.ui_language or i18n.system_language()
        i18n.set_language(s.ui_language or i18n.system_language())
        self.state=HudState(s)
        if not s.enabled:return
        self.win=HudWindow(hud_i18n.HudTranslator(lang,s.data_dir),hud_style.CaptionStyle(s.caption_color,s.size),s.hud_revision)
        if not self.win.patched or self.win.patch_problem:log('QML fallback %s',self.win.patch_problem)
        start(self.win)
        source=_Source()
        source.rate,source.channels=source.input=fmt
        self.a.mode=getattr(s,'mix',0)
        if self.a.mode==1:source.channels=min(2,fmt[1])
        if self.a.mode==2:source.channels=1
        self.a.source=self.source=source
        self.a.set_output(True)
        self.a.active=True
        if s.record:
            path=P(s.record_dir or ROOT/'recordings');path.mkdir(parents=True,exist_ok=True)
            self.a.record_path=path
            source.start_recording(path/('PV-'+time.strftime('%Y%m%d-%H%M%S')+'-'+str(time.time_ns()%1000000)+'.wav'))
        ready=available(s.data_dir)
        for k in LIBRARIES:s.libraries[k]=s.libraries.get(k,False) and k in ready
        if not any(s.libraries.values()):
            self.issue='请在「PV GameSub 字幕设置」准备或开启识别库'
            self.say(self.issue,7);return
        pack=None
        if lang=='zh-Hant':
            self.state.convert=hud_i18n.traditional().translate
            self.state.convert_libraries=set(LIBRARIES)-libraries_with_language(P(s.data_dir),lang)
        elif lang=='en':self.state.force_original=True
        elif lang!='zh-Hans':
            pack=installed_pack(P(s.data_dir),lang)
        self.lang,self.pack=lang,pack
        self.start_worker(0)
        self.active=','.join(k for k,v in s.libraries.items() if v)
        self.say('GameSub  ·  正在加载识别库',3)
    def start_worker(self,retries):
        # A PV process owns one story-song session. Reconfiguration or credit
        # timeout may replace the matcher, but never the game's playback stream.
        self.worker=Worker(self.config,self.source,self.lang,subtitle_pack=self.pack,
            mission_session=P(os.environ['PV_GS_TMP'])/'mission.json',credit_retries=retries)
        self.retry=None
        self.issue=''
        if retries:
            self.restarts+=1
            self.say('GameSub  ·  正在重新加载识别库',2)
    def failed(self,ev,now):
        self.issue=str(ev.get('message',''))[:240]
        log('worker error %s',self.issue)
        self.state.clear()
        self.rev=-1
        self.painted=None
        self.loaded=0;self.loading=0
        if ev.get('retry_delay'):
            self.worker.close()
            self.worker=None
            delay=ev['retry_delay']
            self.retry=(now+delay,ev['retry_count'])
            self.say(f'GameSub  ·  识别超时，{delay} 秒后重试',delay)
        else:
            self.close()
            self.say('GameSub  ·  识别停止，请查看诊断',5)
    def apply(self,s,fmt,st):
        oldstamp=self.stamp;self.stamp=st
        # Keep fingerprint lock and the current line when changing HUD style.
        if self.worker and self.sig==fmt and oldstamp and st[1:]==oldstamp[1:]:
            old=self.config
            restart=('enabled','mix','record','record_dir','data_dir','police_fast_scan','police_in_process','media_stereo_filter','hud_revision','ui_language','subtitle_language')
            if all(getattr(old,k)==getattr(s,k) for k in restart):
                ready=available(s.data_dir)
                libs={k:bool(s.libraries[k] and k in ready) for k in LIBRARIES}
                if libs==old.libraries:
                    s.libraries=libs
                    if s.npc_mode!=old.npc_mode:self.worker.set_npc_mode(s.npc_mode)
                    if s.offset_ms!=old.offset_ms:self.worker.set_offset(s.offset_ms)
                    vars(old).update(vars(s))
                    self.win.style.update(s.caption_color,s.size)
                    self.state.custom_layout=load_custom_layout(s.custom_layout)
                    self.rev=-1;self.screen=None;self.painted=None
                    return
        self.configure(s,fmt,self.sig is None)
    def tick(self,now):
        if now-self.lastpoll>=.4:
            self.lastpoll=now
            st=stamp()
            if self.stamp!=st or self.sig!=self.a.format:
                try:self.apply(config(),self.a.format,st)
                except Exception as e:
                    logging.exception('config')
                    self.close();self.issue=str(e)[:230];self.say('GameSub  ·  识别启动失败，请检查字幕设置',6)
            if now>=self.next_report:
                self.next_report=now+1;self.write_status(now)
        if self.retry and now>=self.retry[0]:
            try:
                # Drop delayed recognition copies, keep the active WAV writer.
                for _ in range(self.source.blocks.qsize()):
                    try:self.source.blocks.get_nowait()
                    except queue.Empty:break
                self.start_worker(self.retry[1])
            except Exception as e:
                logging.exception('retry')
                self.failed({'message':str(e)},now)
        if self.worker:
            self.a.worker_ready=self.worker.ready
            for ev in self.worker.poll_events():
                k=ev.get('event')
                if k=='_failed':
                    self.failed(ev,now);break
                if k=='_gap':self.gaps+=1;self.state.on_gap()
                elif k=='resource_status':
                    self.loaded=ev.get('loaded',0)
                    self.loading=ev.get('loading',0)
                    if self.loaded and not self.loading and not ev.get('issues'):self.issue=''
                    log('loaded=%s loading=%s',self.loaded,ev.get('loading',0))
                    if not ev.get('loading') and self.loaded:
                        problems={row.get('channel') for row in ev.get('issues',[]) if isinstance(row,dict)}
                        self.music_ok=self.config.libraries.get('music') and 'music' not in problems and None not in problems
                        self.reported_audio=False
                        if not self.source.heard_sound:
                            self.say('GameSub  ·  已加载 %d 个库  ·  等待 PV 音频'%self.loaded,4)
                    if ev.get('issues'):self.issue=str(ev['issues'])[:240];log('resources %s',self.issue)
                else:
                    self.state.apply(ev)
                    if k=='caption':
                        def nonempty(ch):
                            return any(ch.get(v) for v in ('source_text','translated_text','translation','source'))
                        rows=[ev]+[ch for ch in (ev.get('channels') or []) if isinstance(ch,dict)]
                        if any(nonempty(ch) for ch in rows):
                            self.captions+=1
                            if any((ch.get('source_kind') or ev.get('source_kind'))=='police' and nonempty(ch) for ch in rows):
                                if not self.police_lines:log('first police caption')
                                self.police_lines+=1
                    if k=='police' and ev.get('status'):self.police_status+=1
                    if ev.get('music'):
                        if not self.music_hits:log('first music match; lyrics HUD')
                        self.music_hits+=1
                    if (k=='caption' and any(nonempty(ch) for ch in rows)) or ev.get('music') or ev.get('status'):
                        self.hit+=1
            self.state.expire()
        if not self.config or not self.config.enabled or not self.win:
            self.blank();return
        if self.worker and self.source and self.loaded and not self.loading and self.worker.ready:
            if self.source.heard_sound and not self.reported_audio:
                self.reported_audio=True
                music='音乐库就绪' if self.music_ok else ('请检查音乐库' if self.config.libraries.get('music') else '音乐库未启用或未安装')
                self.say('GameSub  ·  %s  ·  %s  ·  已加载 %d 个库'%(self.a.input_name,music,self.loaded),5)
            elif not self.source.heard_sound and now>=self.next_wait:
                self.say('GameSub  ·  暂未收到有效音频，请播放电台歌曲',4)
                self.next_wait=now+90
        s=self.config
        if self.screen!=(self.a.desktop,s.fit_16x9):
            ratio=16/9 if s.fit_16x9 else self.a.desktop[0]/max(1,self.a.desktop[1])
            h=min(s.render_height,round(2560/max(.01,ratio)))
            w=max(1,min(2560,round(h*ratio)))
            self.win.resize(w,max(1,h))
            self.screen=(self.a.desktop,s.fit_16x9);self.rev=-1
        if self.state.revision!=self.rev or (self.state.has_police and now-self.latest>.22):
            self.rev=self.state.revision;self.latest=now
            self.win.set_state(self.state.snapshot())
        notice=self.note if s.notice and now<self.till else ''
        if not notice and not self.win.has_content and not self.state.caption and not self.state.music and not self.state.has_police:
            self.blank();return
        if not self.a.credit:return
        if notice and not self.win.has_content and self.painted==(self.rev,notice) and self.last_image:return
        if now-self.latest>.75 and not self.state.music and not self.state.has_police and self.painted==(self.rev,notice):return
        if self.painted==(self.rev,notice) and not self.win.canvas.dirty and now<self.probe_at:return
        self.probe_at=now+.125
        paint_at=time.monotonic()
        image=transparent(self.win)
        if image.isNull():return
        self.painted=(self.rev,notice)
        tw,th=image.width(),image.height()
        if notice:
            image=image.copy()  # keep notices out of the persistent scene target
            p=QPainter(image)
            font=QFont('Noto Sans CJK SC');font.setPixelSize(max(17,round(th/38)));font.setHintingPreference(QFont.PreferFullHinting);p.setFont(font)
            width=min(tw-12,p.fontMetrics().horizontalAdvance(notice)+48)
            r=QRect((tw-width)//2,th//18,width,max(39,th//18))
            p.setPen(Qt.NoPen);p.setBrush(QColor(12,23,36,221));p.drawRoundedRect(r,12,12)
            p.setPen(QColor('#abf5db'));p.drawText(r,Qt.AlignCenter,notice);p.end()
        # Crop to the actual HUD. Only changed, tightly packed pixels cross
        # into the canvas. Never request a buffer until PV has consumed it.
        packed=pack_canvas(image,s.hud_opacity,s.fit_16x9)
        cost=(time.monotonic()-paint_at)*1000
        self.paint_sum+=cost;self.paint_count+=1;self.paint_max=max(self.paint_max,cost)
        if packed is None:self.blank();return
        rect,pixels=packed
        if self.last_image==(rect,pixels):return
        self.buf[:len(pixels)]=pixels
        self.a.send(rect);self.last_image=(rect,pixels);self.frames+=1
        sent=time.monotonic()
        gap=sent-self.last_push
        if self.last_push and 0<gap<=.100:
            self.upload_gaps[0 if gap<=.020 else 1 if gap<=.036 else 2 if gap<=.055 else 3]+=1
        self.last_push=sent
        if self.state.music:self.song_paints+=1
        cap=self.state.caption or {}
        if self.state.has_police or cap.get('source')=='police' or any(ch.get('source')=='police' for ch in cap.get('channels',())):
            self.police_paints+=1
    def blank(self):
        if self.a.credit and self.last_image is not None:
            self.a.send([0]*7);self.last_image=None;self.painted=None;self.last_push=0
    def write_status(self,now):
        a=self.a;src=self.source
        info=dict(pid=os.getpid(),ts=time.time(),enabled=bool(self.config and self.config.enabled),
                  ready=bool(self.worker and self.worker.ready),loaded=getattr(self,'loaded',0) if self.worker else 0,
                  rate=a.format[0] if a.last else 0,channels=src.channels if src and a.last else 0,audio=bool(src and src.heard_sound),
                  recent=now-a.last<2,peak=round(a.peak,4),drops=a.drops,preload_packets=a.warmup,packets=a.counter,
                  recording=bool(src and src.recording),active=self.active,hit=self.hit,uploads=self.frames,
                  restarts=self.restarts,retry_seconds=max(0,int(self.retry[0]-now+.99)) if self.retry else 0,
                  error=self.issue or a.error)
        mix=a.mixer
        info.update(display_mode=getattr(self.config,'display_mode',None),
                    subtitle_locale=language(self.config) if self.config else '')
        info.update(hud_target_hz=60,paint_count=self.paint_count,upload_gap_buckets=self.upload_gaps,
                    paint_ms_mean=round(self.paint_sum/max(1,self.paint_count),3),paint_ms_max=round(self.paint_max,3))
        info.update(apu_packets=mix.total if mix else 0,mono_frames=mix.seen[0] if mix else 0,
                    stereo_frames=mix.seen[1] if mix else 0,peak_streams=mix.high_water if mix else 0,
                    mixer_overruns=mix.overruns if mix else 0,music_hits=getattr(self,'music_hits',0))
        info.update(version='1.1.4',input=a.input_name,output_status=getattr(a.output,'status',a.output_error or 'off'),
                    output_blocks=a.output_blocks,output_audible=a.output_valid,
                    output_peak_lrc=[round(v,5) for v in a.channel_peaks],
                    queue_drops=a.queue_drops,prebuffer_drops=a.prebuffer_drops,worker_gaps=self.gaps,
                    loading=getattr(self,'loading',0),output_detail=getattr(a.output,'detail',''),
                    apu_limited=mix.limited if mix else 0,police_lines=self.police_lines,police_status=self.police_status,
                    captions=self.captions,song_paints=self.song_paints,police_paints=self.police_paints,
                    submitted=a.draw[0],draws=a.draw[1],canvas_errors=a.draw[2])
        if self.worker:
            tail=getattr(self.worker,'_stderr_tail',b'').lower()
            info.update(epoch=getattr(self.worker,'epoch',None),in_flight=getattr(self.worker,'_in_flight',None),
                        worker_flags=[w for w in ('priority provider unavailable','priority provider failed','police discovery','traceback','timed out','cannot open','resource unavailable') if w.encode() in tail])
        key=(info['input'],info['output_status'],info['output_detail'])
        if key!=getattr(self,'log_audio_state',None) and now>=getattr(self,'audio_note_after',0):
            log('input=%s status=%s detail=%s',*key)
            self.log_audio_state=key;self.audio_note_after=now+15
        atomic(STATE/'live.json',info)
def pump(app,e,a):
    # A late consumer can release the single shared canvas between ticks.
    # Wake on that ACK, but never block the Qt event pump for a whole slow
    # game frame, spin on a ready event, or queue extra obsolete images.
    period=1/60
    deadline=time.monotonic()
    while not a.stop.is_set():
        left=deadline-time.monotonic()
        if left>0 and a.stop.wait(left):break
        if not a.credit:
            a.ready.wait(period)
            if a.stop.is_set():break
        now=time.monotonic()
        app.processEvents()
        e.tick(time.monotonic())
        busy=e.last_image is not None or (e.win is not None and e.win.has_content)
        if busy:
            # Count rendering time towards this period. Rebase after a late
            # callback instead of rendering a burst to catch up.
            deadline=max(deadline,now-.001)+period
            if deadline<time.monotonic():deadline=time.monotonic()
        else:
            deadline=now+1/30

def main(a):
    with guard,link,mmap.mmap(4,2560*1440*4) as buf,tempfile.TemporaryDirectory(dir=STATE) as tmp:
        os.environ['PV_GS_TMP']=tmp
        app=QGuiApplication([])
        app.setQuitOnLastWindowClosed(False)
        e=Engine(a,buf)
        log('GameSub Linux started')
        try:
            pump(app,e,a)
        finally:
            e.write_status(time.monotonic())
            log('summary input=%s output=%s valid=%d music=%d policeLines=%d policeStatus=%d captions=%d draw=%d errors=%d',
                a.input_name,getattr(a.output,'status',a.output_error or 'off'),a.output_valid,e.music_hits,e.police_lines,e.police_status,e.captions,a.draw[1],a.draw[2])
            e.close()
            if e.win:dispose(e.win)
            atomic(STATE/'last.json',read(STATE/'live.json'))
            (STATE/'live.json').unlink(missing_ok=True)
            log('stopped; HUD changes=%s, events=%s, audio drops=%s',e.frames,e.hit,a.drops)
if __name__=='__main__':
    try:main(audio)
    except Exception:
        logging.exception('GameSub bridge')
        raise
