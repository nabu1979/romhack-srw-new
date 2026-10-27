# SPDX-License-Identifier: MIT
import unittest
from test_bom_cd_idle_guard import GuardTests,MASKPORT,BASE,STOP
import music_cd_spu_idle as g
from native_mips import words
class MusicGuardTests(GuardTests):
 def music_fixture(self):
  m,_=super().fixture();b,a=g.generate(BASE);m.code.update(words(b,BASE))
  for p,v in g.SPU_WORDS.items():m.put(p,v)
  m.put(0x1f8010c8,0)
  return m,a
 def invoke(self,m,a):
  r=[0x11220000+i for i in range(32)];r[0]=0;r[29]=0x801ff000;r[31]=STOP
  m.r=r.copy();m.pc=a.labels['entry'];m.next_pc=m.pc+4;m.pending_load=None;m.writes=[];m.load_hazards=[];m.hi=123;m.lo=456
  for _ in range(1200):
   if m.pc==STOP:break
   m.step()
  self.assertEqual(m.pc,STOP);self.assertFalse(m.load_hazards)
  for i in range(32):
   if i!=2:self.assertEqual(m.r[i],r[i])
  self.assertEqual((m.hi,m.lo),(123,456));self.assertEqual(m.get(MASKPORT,2),0x1d)
  for p,n,v in m.writes:self.assertTrue(r[29]-80<=p<p+n<=r[29] or(p,n)==(MASKPORT,2))
  return m.r[2]
 def test_music_short_probe(self):
  m,a=self.music_fixture();self.assertEqual(self.invoke(m,a),1)
 def test_music_spu_and_cd_reject(self):
  cases=[(p,v^1)for p,v in {**g.WORDS,**g.SPU_WORDS}.items()]
  cases +=[(0x1f8010c8,0x1000000),(0x1f8010b8,0x1000000),(0x1f8010f4,0x10000000),(0x1f8010f4,0x8000000)]
  for p,v in cases:
   m,a=self.music_fixture();m.put(p,v);self.assertEqual(self.invoke(m,a),0,hex(p))
if __name__=='__main__':unittest.main()
