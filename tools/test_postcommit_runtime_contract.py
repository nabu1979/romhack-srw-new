# SPDX-License-Identifier: MIT
"""MIPS ownership checks with explicit mock resource callbacks; no GPU claim."""
import unittest
from native_mips import Machine,words
from postcommit_runtime_contract import generate
import skip_single_press_v2 as r
from mapped_prompt_receipt_bridge import BRIDGE_REQUEST_SEQ
C=dict(controller=0x80510000,master=0x80510100,transaction=0x80510200,gpu=0x80510300,
 lease=0x80510400,task=0x80510800,sequence=0x80510900,ready=0x80510a00,
 capture=0x80520000,check=0x80520010)
B,A=generate(0x80500000,**C);STOP=0x81234560
class OwnershipTests(unittest.TestCase):
 def fixture(self,name):
  code=words(B,A.base)
  for p in (C['capture'],C['check']):code.update({p:0x24020001,p+4:0x03e00008,p+8:0})
  m=Machine(code,A.labels[name]);m.r[29]=0x801ff000;m.r[31]=STOP
  for p in range(r.STATE,r.STATE+256,4):m.put(p,0)
  for key in C:
   if key not in ('capture','check'):
    for p in range(C[key],C[key]+256,4):m.put(p,0)
  m.put(r.STATE+r.GEN,7);m.put(r.STATE+r.REQUEST_GEN,7);m.put(r.STATE+BRIDGE_REQUEST_SEQ,3)
  for p,v in ((C['controller'],6),(C['controller']+16,int(name=='capture')),(C['master']+12,1),
              (C['transaction'],10),(C['gpu'],4),(C['gpu']+16,0),(C['sequence'],2),(C['ready'],1)):m.put(p,v)
  for p in (C['controller']+8,C['master']+4,C['transaction']+4,C['gpu']+4,C['sequence']+4):m.put(p,3)
  for p in (C['controller']+4,C['master']):m.put(p,7)
  for p in (C['master']+8,C['transaction']+8,C['gpu']+8,C['sequence']+8):m.put(p,8)
  m.writes=[];return m
 def run_m(self,m):
  before=m.r[:];lo,hi=m.lo,m.hi
  for _ in range(1000):
   if m.pc==STOP:break
   m.step()
  else:self.fail('budget')
  self.assertFalse(m.load_hazards);self.assertEqual(m.r[4:8],before[4:8]);self.assertEqual(m.r[16:24],before[16:24]);self.assertEqual(m.r[29],before[29]);self.assertEqual((m.lo,m.hi),(lo,hi))
  self.assertTrue(all(before[29]-24<=p<before[29] for p,n,v in m.writes));return m.r[2]
 def test_success_before_and_after_terminal_consumption(self):
  for name in('capture','check'):
   m=self.fixture(name);self.assertEqual(self.run_m(m),1)
   self.assertEqual(sum(p==C[name]for p in m.executed),1)
 def test_each_owned_phase_or_identity_drift_rejects(self):
  addresses=[C['controller'],C['controller']+4,C['controller']+8,C['controller']+16,C['master'],C['master']+4,C['master']+8,C['master']+12,
   C['transaction'],C['transaction']+4,C['transaction']+8,C['transaction']+20,C['gpu'],C['gpu']+4,C['gpu']+8,C['gpu']+16,C['gpu']+20,C['lease'],C['lease']+4,C['task'],C['sequence'],C['sequence']+4,C['sequence']+8,C['ready'],r.STATE+r.REQUEST_GEN]
  for name in('capture','check'):
   for p in addresses:
    with self.subTest(name=name,p=hex(p)):
     m=self.fixture(name);m.put(p,m.get(p)^0x10);self.assertEqual(self.run_m(m),0);self.assertNotIn(C[name],m.executed)
 def test_resource_rejection_preserved(self):
  m=self.fixture('check');m.code[C['check']]=0x24020000;self.assertEqual(self.run_m(m),0)
 def test_completed_gpu_contract_comes_from_real_generated_restore(self):
  # Native primitive execution plus explicit DMA-byte completion model; not GPU hardware.
  from test_map_vram_transaction import Fixture,STATE
  f=Fixture();self.assertEqual(f.invoke(0,10,token=3,owner=8),0)
  f.hardware_complete();self.assertEqual(f.invoke(2,11,token=3,owner=8),1)
  self.assertEqual(f.invoke(1,12,token=3,owner=8),0)
  f.hardware_complete();self.assertEqual(f.invoke(2,13,token=3,owner=8),1)
  self.assertEqual(f.m.get(STATE+16),0,'RESTORED consumes backup-valid, it is not BACKED_UP')
  for name in ('capture','check'):
   m=self.fixture(name)
   for off in range(0,24,4):m.put(C['gpu']+off,f.m.get(STATE+off))
   self.assertEqual(self.run_m(m),1)
if __name__=='__main__':unittest.main()
