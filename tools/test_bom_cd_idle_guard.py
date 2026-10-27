# SPDX-License-Identifier: MIT
"""Actual generated guard/native mask swap, explicitly modeled MMIO registers."""
import unittest
from pathlib import Path
from native_mips import Machine,words
import bom_cd_idle_guard as g
BASE,STATE,STOP=0x80400000,0x80410000,0x81234560
MASKPORT=0x1f801074
class GuardTests(unittest.TestCase):
 def fixture(self,mask=0x1d):
  b,a=g.generate(BASE,STATE);boot=Path(__file__).resolve().parents[1]/'private/inputs/main/identity/BOOT.bin'
  if not boot.exists():self.skipTest('private original absent')
  raw=boot.read_bytes();import hashlib
  self.assertEqual(hashlib.sha256(raw).hexdigest(),'72062905696ec39575ed3593f3d3a93f6fc330263d7f1328afb76e737ac05a50')
  code=words(b,BASE);code.update(words(raw[0x4abac-0x30000+2048:0x4abc8-0x30000+2048],0x8004abac));m=Machine(code,BASE)
  for p,v in g.WORDS.items():m.put(p,v)
  for p,v in g.BYTES.items():m.put(p,v,1)
  for p,v in ((0x800fe2d0,0x25),(0x8005b938,0),(MASKPORT,mask),(0x1f801070,0),(0x1f8010b8,0),(0x1f8010f4,0)):m.put(p,v)
  m.put(0x1f801800,0x58,1)
  for off in range(0,g.SIZE,4):m.put(STATE+off,0)
  return m,a
 def call(self,m,a,name):
  r=[0x11220000+i for i in range(32)];r[0]=0;r[29]=0x801ff000;r[31]=STOP
  m.r=r.copy();m.pc=a.labels[name];m.next_pc=m.pc+4;m.pending_load=None;m.writes=[];m.load_hazards=[];m.hi=123;m.lo=456
  n=0
  while m.pc!=STOP:m.step();n+=1;self.assertLess(n,1200)
  self.assertFalse(m.load_hazards)
  for i in range(32):
   if i!=2:self.assertEqual(m.r[i],r[i],i)
  self.assertEqual((m.hi,m.lo),(123,456))
  for p,size,_ in m.writes:self.assertTrue(STATE<=p<p+size<=STATE+g.SIZE or r[29]-g.FRAME<=p<p+size<=r[29] or(p,size)==(MASKPORT,2),hex(p))
  return m.r[2]
 def test_observed_idle_fifo_retained_and_mask_restored(self):
  for mask in (0,0x1d,0x7ff):
   for status in (0x18,0x58):
    m,a=self.fixture(mask);m.put(0x1f801800,status,1)
    self.assertEqual(self.call(m,a,'acquire'),1);self.assertEqual(m.get(MASKPORT,2),0)
    self.assertEqual(self.call(m,a,'release'),1);self.assertEqual(m.get(MASKPORT,2),mask)
    self.assertEqual(m.get(STATE),0);self.assertEqual(m.get(0x1f801800,1),status)
 def test_all_idle_mismatches_release_mask(self):
  cases=[(p,4,v^1)for p,v in g.WORDS.items()]+[(p,1,v^1)for p,v in g.BYTES.items()]
  cases +=[(0x800fe2d0,4,0x225),(0x800fe2d0,4,5),(0x8005b938,4,0xffffffff),(0x1f801070,4,4),(0x1f8010b8,4,0x01000000),(0x1f8010f4,4,0x08000000),(0x1f801800,1,0x98),(0x1f801800,1,0x38),(0x1f801800,1,0x10)]
  for p,n,v in cases:
   m,a=self.fixture();m.put(p,v,n);self.assertEqual(self.call(m,a,'acquire'),0,(hex(p),v));self.assertEqual(m.get(MASKPORT,2),0x1d);self.assertEqual(m.get(STATE),0)
 def test_release_drift_returns_failure_but_restores(self):
  for p,n,v in [(0x8005b938,4,1),(0x1f801070,4,4),(0x8005b930,1,0x12),(0x800785ec,4,4),(0x8005b830,4,0x1f801078)]:
   m,a=self.fixture();self.assertEqual(self.call(m,a,'acquire'),1);m.put(p,v,n)
   self.assertEqual(self.call(m,a,'release'),0);self.assertEqual(m.get(MASKPORT,2),0x1d);self.assertEqual(m.get(STATE),0)
 def test_unknown_lock_is_not_released(self):
  m,a=self.fixture();m.put(STATE,0xabcdef)
  for op in ('acquire','release'):self.assertEqual(self.call(m,a,op),0);self.assertEqual(m.get(STATE),0xabcdef);self.assertEqual(m.get(MASKPORT,2),0x1d)
if __name__=='__main__':unittest.main()
