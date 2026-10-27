# SPDX-License-Identifier: MIT
"""Native wrapper ABI model with explicit adversarial helper mocks."""
import unittest
from native_mips import Machine,words
from resident_loader import Asm
from postcommit_dispatch_wrapper import generate,SAVED
BASE=0x80500000;OBS=0x80510000;RESET=0x80510200;CLEAR=0x80510400
BR={'dispatch':0x80511000,'root':0x80511100,'restore':0x80511200}
B,A=generate(BASE,observe=OBS,reset=RESET,resource_clear=CLEAR,bridge=BR)
class WrapperTests(unittest.TestCase):
 def test_all_hooks_preserve_registers_and_tail_existing_bridge(self):
  code=words(B,BASE)
  for p in(OBS,RESET,CLEAR):
   a=Asm(p)
   for i,r in enumerate(SAVED[:-1]):a.li(r,0xA0+i)
   a.jr('ra');code.update(words(a.finish(),p))
  for name in BR:
   m=Machine(code,A.labels[name]);m.r[29]=0x801ff000;m.r[31]=0x800b1234;m.lo=0xA5;m.hi=0x5A;before=m.r[:]
   for _ in range(1000):
    if m.pc==BR[name]:break
    m.step()
   else:self.fail('budget')
   self.assertEqual(m.r,before);self.assertEqual((m.lo,m.hi),(0xA5,0x5A));self.assertFalse(m.load_hazards)
   self.assertTrue(all(0x801fefb0<=p<0x801ff000 for p,n,v in m.writes))
   self.assertEqual(sum(p==OBS for p in m.executed),int(name=='dispatch'))
   self.assertEqual(sum(p==RESET for p in m.executed),int(name!='dispatch'))
   self.assertEqual(sum(p==CLEAR for p in m.executed),int(name!='dispatch'))
if __name__=='__main__':unittest.main()
