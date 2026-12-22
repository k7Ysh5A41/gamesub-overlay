# SPDX-License-Identifier: GPL-3.0-only
"""Regression tests for PV's pre-mix voices. No audio hardware required."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from apu import *
import unittest
class Check(unittest.TestCase):
    def test_stereo_and_mono(self):
        m=Mixer()
        for i in range(3):
            for ch,stream in [(1,0),(2,7)]:
                x=np.full((960,ch),.25,dtype='float32')
                if ch==2:x[:,1]=-.4
                m.push(stream,x,0)
        blocks=list(m.read(140000))
        self.assertEqual([t for _,t in blocks],list(range(0,140000,10000)))
        a=np.concatenate([x for x,_ in blocks])
        self.assertFalse(a[:DELAY].any())
        np.testing.assert_allclose(a[DELAY:],np.tile([.25,-.4,.25],(2880,1)))
        self.assertEqual(m.seen,[2880,2880])
        self.assertEqual(m.overruns,0)
    def test_reuse_and_wrap(self):
        m=Mixer()
        for batch in range(200):
            when=batch*20000
            m.push(14,np.full((960,2),.1,np.float32),when)
            for x,t in m.read(when+20000):
                if t>=80000:np.testing.assert_allclose(x[:,:2],.1)
        self.assertEqual(m.overruns,0)
        list(m.read(4200000))
        list(m.read(4350000))
        self.assertIsNone(m.clock)
        m.push(14,np.full((479,1),.3,np.float32),5000000)
        x=list(m.read(5090000))[-1][0]
        np.testing.assert_allclose(x[:479,2],.3)
        self.assertFalse(x[:,:2].any())
        self.assertFalse(x[-1].any())
    def test_cap_and_nonfinite(self):
        m=Mixer()
        for i in range(300):m.push(i,np.full((120,1),np.nan,np.float32),0)
        self.assertEqual(m.high_water,256)
        self.assertEqual(m.overruns,44)
        self.assertTrue(all(np.isfinite(x).all() for x,t in m.read(90000)))
if __name__=='__main__':unittest.main()
