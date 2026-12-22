# SPDX-License-Identifier: GPL-3.0-only
"""Controls for upstream GameSub layout schema v1."""
from common import *
from gamesub_overlay.hudstate import load_custom_layout
DOC=CFG/'hud-layout.json'
LAYERS={'dialogue':('Radio',.28,.60,0),'npc':('Pedestrians',.25,.755,2),'lyrics':('Music',.77,.23,1),
        'policeStatus':('Police status card',.025,.415,3),'policeRadio':('Police',.38,.10,3)}
def new():
    return dict(version=1,modules={k:dict(x=v[1],y=v[2],scale=1,width=1) for k,v in LAYERS.items()})
class Control:
    def __init__(self,s):
        self.doc=load_custom_layout(s.custom_layout or str(DOC)) or new()
        self.layer='dialogue'
    def rows(self,s):
        r=[('use','Custom layout',{True:'On',False:'Off'}),('part','Component',{k:v[0] for k,v in LAYERS.items()}),
          ('x','Horizontal',(0,100,1,'%')),('y','Vertical',(0,100,1,'%')),('scale','Scale',(50,200,5,'%'))]
        if self.layer in ('npc','dialogue'):r.append(('width','Line width',(50,150,5,'%')))
        return r+[('!show','Preview HUD','›')]
    def get(self,s,k):
        if k=='use':return bool(s.custom_layout)
        if k=='part':return self.layer
        return round(self.doc['modules'][self.layer].get(k,1)*100)
    def set(self,s,k,val):
        if k=='part':self.layer=val;return
        if k=='use' and not val:s.custom_layout='';return
        if k!='use':self.doc['modules'][self.layer][k]=val/100
        atomic(DOC,self.doc)
        s.custom_layout=str(DOC)
    def demo(self):return LAYERS[self.layer][3]
