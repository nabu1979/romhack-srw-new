# SPDX-License-Identifier: MIT
"""Actual emitted plan+pool+reader with explicit native CD/idle boundaries."""
import unittest
from native_mips import Machine,words
from verify_lzb_native import Trace
import music_raw_pool as pool
import music_raw_request_native as plan
import music_raw_reader as reader
from music_raw_request import normalize
PBASE,META,PAYLOAD=0x8023D000,0x80250000,0x80300000
NBASE,STATE,BUSY,RBASE,IDLE=0x80240000,0x80251000,0x80251040,0x80242000,0x80253000
DIRS={12:(0,1000000,1,2,3,4),13:(0,1000000,5,6,7,8)}
CAT=[(12,1171,3000),(13,2050,4010),(13,8191,262000)]
class Harness:
 def __init__(self):
  self.p=pool.emit(PBASE,META,PAYLOAD);n,na=plan.generate(NBASE,STATE,CAT,DIRS,7)
  r,ra=reader.generate(RBASE,BUSY,STATE,na.labels['entry'],self.p['entries'],IDLE)
  code=words(self.p['code'],PBASE);code.update(words(n,NBASE));code.update(words(r,RBASE));self.m=Machine(code,0);self.entry=ra.labels['entry']
  for addr,data in [(PBASE,self.p['code']),(NBASE,n),(RBASE,r)]:
   self.m.memory.update({addr+i:b for i,b in enumerate(data)})
  for p in range(STATE,BUSY+4,4):self.m.put(p,0)
  for file,ws in DIRS.items():
   for i,w in enumerate(ws):self.m.put(plan.DIRECTORY+24*file+4*i,w)
  self.m.put(plan.MEDIA_EPOCH,0);self.m.put(0x1f801074,0x1d,2)
  self.native=0;self.checks=0;self.idle=True;self.on_check=None;self.native_fail=False
  self.m.r[29]=0x801ff000;self.m.r[31]=0x81234560;self.m.pc=self.p['entries']['init'];self.m.next_pc=self.m.pc+4
  while self.m.pc!=0x81234560:self.m.step()
 def raw(self,file,offset,span):return bytes((file*11+offset+i*7)&255 for i in range(span))
 def run(self,row=CAT[0],dst=0x80190000,issuer=None):
  f,o,n=row;issuer=issuer or (0x8003420C if f==12 else 0x80034248)
  m=self.m;regs=[0x11220000+i for i in range(32)];regs[0]=0;regs[4:8]=[f,dst,o,n];regs[29]=0x801ff000;regs[31]=issuer
  m.r=regs.copy();m.hi=0x12345678;m.lo=0x87654321;m.pc=self.entry;m.next_pc=m.pc+4;m.pending_load=None;m.executed=Trace();m.load_hazards=[]
  native_before=self.native;self.checks=0
  expected=normalize(issuer,f,dst,o,n,file_size=DIRS.get(f,(0,0))[1],media_epoch=m.get(plan.MEDIA_EPOCH),revision=7,tuples=set(CAT))
  tail=bytes(range(32))
  if expected:m.memory.update({dst+expected.span+i:b for i,b in enumerate(tail)})
  while m.pc!=issuer:
   assert m.executed.count<3000000
   assert m.get(0x1f801074,2)==0x1d or getattr(self,'inside_short_probe',lambda:False)(),'rawcopy must not hold IRQ mask'
   if m.pc==IDLE:
    self.checks+=1
    if self.on_check:self.on_check(self,self.checks)
    m.r[2]=int(self.idle);m.pc=m.r[31];m.next_pc=m.pc+4
   elif m.pc==reader.NATIVE:
    self.native+=1;assert m.r[4:8]==[f,dst,o,n]
    if self.native_fail or expected is None:m.r[2]=0
    else:
     m.memory.update({dst+i:b for i,b in enumerate(self.raw(f,expected.raw_offset,expected.span))});m.r[2]=expected.result
    m.r[3]=0x77773333;m.pc=m.r[31];m.next_pc=m.pc+4
   else:m.step()
  assert not m.load_hazards and m.r[16:32]==regs[16:32]
  assert (m.hi,m.lo)==(0x12345678,0x87654321)
  assert m.get(BUSY)==0
  if expected and not self.native_fail:
   assert m.r[2]==expected.result
   assert bytes(m.get(dst+i,1)for i in range(expected.span))==self.raw(f,expected.raw_offset,expected.span)
   assert bytes(m.get(dst+expected.span+i,1)for i in range(32))==tail
  return dict(native=self.native-native_before,result=m.r[2],instructions=m.executed.count)
class ReaderTests(unittest.TestCase):
 def test_A_B_A_and_MAP_root_independence(self):
  h=Harness();self.assertEqual(h.run()['native'],1);self.assertEqual(h.run(CAT[1])['native'],1)
  h.m.put(0x8007253c,0x80078000);h.m.put(0x8021000c,99);h.m.put(0x80211a0c,77)
  self.assertEqual(h.run()['native'],0)
  h.m.put(plan.MEDIA_EPOCH,1);self.assertEqual(h.run()['native'],1);self.assertEqual(h.run()['native'],0)
 def test_guard_drift_and_native_failure(self):
  h=Harness();h.run();h.idle=False;self.assertEqual(h.run()['native'],1)
  h.idle=True
  def drift(h,n):
   if n==2:h.m.put(plan.MEDIA_EPOCH,h.m.get(plan.MEDIA_EPOCH)+1)
  h.on_check=drift;self.assertEqual(h.run()['native'],1);h.on_check=None
  h.native_fail=True;h.m.put(plan.MEDIA_EPOCH,7);r=h.run();self.assertEqual((r['native'],r['result']),(1,0))
 def test_unknown_and_directory_rejection(self):
  h=Harness();self.assertEqual(h.run(issuer=0x800343A0)['native'],1)
  h.m.put(plan.DIRECTORY+12*24+20,99);self.assertEqual(h.run()['native'],1)
 def test_large_padded_copy_unmasked(self):
  h=Harness();self.assertEqual(h.run(CAT[2])['native'],1);self.assertEqual(h.run(CAT[2])['native'],0)
if __name__=='__main__':unittest.main()
