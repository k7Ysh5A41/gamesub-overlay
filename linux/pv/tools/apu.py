# SPDX-License-Identifier: GPL-3.0-only
"""Clocked recognition copy of PengVIn's pre-mix Opus voices.
Decoder workers deliver short bursts, sometimes concurrently. The second ABI
argument is a *stream ID*. Keep a separate write cursor for each voice, never
concatenate unrelated clips or re-open the worker on a channel change.
"""
import numpy as np

RATE = 48000
PERIOD = 480                   # 10 ms
DELAY = 8 * PERIOD             # jitter buffer, includes the typical 20 ms decode
CAPACITY = RATE * 2
class Mixer:
    def __init__(self):
        self.ring=np.zeros((CAPACITY,3),dtype='float32')
        self.head=0
        self.clock=None
        self.end={}
        self.until=0
        self.overruns=0
        self.seen=[0,0]
        self.recent=0
        self.total=0
        self.high_water=0
        self.limited=0
        self.gain=[1.,1.]

    def push(self,voice,pcm,now):
        frames,ch=pcm.shape
        if not 0<frames<=5760 or ch not in (1,2):return
        if self.clock is None:self.clock=now
        self.seen[ch-1]+=frames
        self.total+=1
        self.recent=now
        # Align simultaneous arrivals. A new stream starts just ahead of the
        # read head. A continuing stream follows its own samples, not wall jitter.
        pos=self.end.get((voice,ch),-1)
        if pos<self.head:pos=self.head+DELAY
        if pos+frames>self.head+CAPACITY or (len(self.end)>=256 and (voice,ch) not in self.end):
            self.overruns+=1
            return
        self.end[voice,ch]=pos+frames
        self.high_water=max(self.high_water,len(self.end))
        self.until=max(self.until,pos+frames)
        begin=pos%CAPACITY
        n=min(CAPACITY-begin,frames)
        # LR hold stereo tracks. Mono voice data is a separate centre lane.
        lane=slice(0,2) if ch==2 else slice(2,3)
        self.ring[begin:begin+n,lane]+=pcm[:n]
        if n<frames:self.ring[:frames-n,lane]+=pcm[n:]

    def read(self,now):
        if self.clock is None:return
        if now-self.clock>250000:
            self.ring.fill(0);self.end.clear();self.clock=None
            self.until=self.head;self.overruns+=1
            return
        while self.clock+10000<=now:
            p=self.head%CAPACITY
            out=self.ring[p:p+PERIOD].copy()
            self.ring[p:p+PERIOD]=0
            self.head+=PERIOD
            pts=self.clock
            self.clock+=10000
            if self.head%(PERIOD*10)==0:
                self.end={k:v for k,v in self.end.items() if v>=self.head}
            np.nan_to_num(out,copy=False,nan=0.,posinf=0.,neginf=0.)
            # Separate limiting for the two stereo lanes and the accumulated
            # mono voices. Preserve relative L/R gain and recover gradually.
            for i,lane in enumerate((out[:,:2],out[:,2])):
                peak=float(np.abs(lane).max())
                if peak>1:self.limited+=1
                g=min(1.,self.gain[i]*1.012,1./max(1.,peak))
                if g<1:lane*=g
                self.gain[i]=g
            np.clip(out,-1,1,out=out)
            yield out,pts
            if self.head>=self.until and now-self.recent>250000:
                self.clock=None
                self.end.clear()
                return
