# SPDX-License-Identifier: MIT
"""Extension native init/BSS installation with original decoder; CD/BIOS explicit."""
import unittest,struct
from pathlib import Path
import skip_cache_extension as e
import skip_full_resident as legacy
import skip_component_layout as layout
import map_postdecode_hook as post
from native_mips import words
from test_map_postdecode_hook import HiLoMachine
from verify_lzb_native import Trace
from test_map_decode_cache import PACKED_FILE
ROOT=Path(__file__).resolve().parents[1];STOP=0x81234560
class ExtensionTests(unittest.TestCase):
 def machine(self,extended=True):
  boot=(ROOT/'private/inputs/main/identity/BOOT.bin').read_bytes();target=bytearray(boot);target[0x22f0]=8
  mp=(ROOT/'private/research/battle/main_MAP.decompressed').read_bytes()
  image,c,m=(e.contract if extended else legacy.contract)(boot,bytes(target),mp)
  code=words(boot[2048:],0x80030000);code.update(words(mp,0x80116370));code.update(words(image[:65536],layout.CODE))
  if extended:code.update(words(image[65536:],e.BASE))
  for p,before,after in c['patches']:self.assertEqual(code[p],before);code[p]=after
  x=HiLoMachine(code,m['init_entry']);ram=(ROOT/'private/user_states/NEWBOOTEXE_1.ram').read_bytes();x.memory={0x80000000+i:b for i,b in enumerate(ram[:0x200000])}
  x.memory.update({layout.CODE+i:b for i,b in enumerate(image[:65536])})
  if extended:x.memory.update({e.BASE+i:b for i,b in enumerate(image[65536:])})
  for lo,hi in [(layout.CODE_END,layout.END)]+([(e.META,e.END)]if extended else[]):
   for p in range(lo,hi,4):x.put(p,0xa5a5a5a5)
  x.r=[0]*32;x.r[29]=0x801ff000;x.r[31]=STOP;x.executed=Trace();x.writes=[]
  while x.pc!=STOP:self.assertLess(x.executed.count,350000);x.step()
  self.assertEqual(x.r[2],1);self.assertFalse(x.load_hazards)
  if extended:
   self.assertEqual(bytes(x.get(e.BASE+i,1)for i in range(e.CAPACITY)),image[65536:])
   self.assertTrue(all(x.get(p)==0 for p in range(e.META,e.END,4)))
  self.assertEqual(bytes(x.get(layout.CODE+i,1)for i in range(65536)),image[:65536])
  return x,m,c
 def load(self,x,current=2):
  packed=PACKED_FILE.read_bytes();r=[0x11220000+i for i in range(32)];r[0]=0;r[29]=0x801fe000;r[31]=STOP
  x.r=r;x.pc=0x800be828;x.next_pc=x.pc+4;x.pending_load=None;x.hi=123;x.lo=456;x.executed=Trace();x.load_hazards=[];x.writes=[]
  x.put(0x8010289c,current);x.put(0x800785ec,0);x.put(0x800fe2d0,0x25)
  reads=flush=decode=bss=0
  while x.pc!=STOP:
   self.assertLess(x.executed.count,15000000)
   if x.pc==0x80032a18:
    self.assertEqual(x.r[4:6],[8,0x80190000]);reads+=1;x.memory.update({0x80190000+i:b for i,b in enumerate(packed)})
    x.r[2]=0x80190000;x.pc=x.r[31];x.next_pc=x.pc+4
   elif x.pc==0xa0:
    self.assertEqual(x.r[9],0x44);flush+=1;ra=x.r[31]
    for i in [1,*range(2,16),24,25]:x.r[i]=0xbad00000+i
    x.hi=0xabcdef;x.lo=0x987654;x.pc=ra;x.next_pc=ra+4
   else:
    decode+=x.pc==post.NATIVE;bss+=x.pc==e.BSS_NATIVE;x.step()
  self.assertFalse(x.load_hazards)
  return {'reads':reads,'decode':decode,'flush':flush,'bss':bss,'instructions':x.executed.count}
 def test_cold_init_and_complete_native_map_loader(self):
  a,_,_=self.machine(False);old=self.load(a);regs=a.r.copy();hl=(a.hi,a.lo);del a
  x,m,c=self.machine();new=self.load(x)
  self.assertEqual(x.r,regs);self.assertEqual((x.hi,x.lo),hl)
  self.assertEqual((old['reads'],old['decode'],old['flush'],old['bss']),(1,1,1,1))
  self.assertEqual((new['reads'],new['decode'],new['flush'],new['bss']),(1,1,2,1))
  target=m['extension_components']['bom_raw_cache']['labels']['entry'];patch=0x0c000000|((target>>2)&0x3ffffff)
  self.assertEqual(x.get(e.BOM_SITE),patch);self.assertEqual(x.get(e.BOM_SITE+4),e.BOM_DELAY)
  same=self.load(x,1);self.assertEqual((same['reads'],same['decode'],same['flush'],same['bss']),(0,0,0,1));self.assertEqual(x.get(e.BOM_SITE),patch)
  again=self.load(x,2);self.assertEqual((again['reads'],again['decode'],again['flush'],again['bss']),(1,1,2,1))
  print('BOM extension native MAP',dict(old=old,new=new,same=same,reload=again,core_sha=m['image_sha256']))
 def test_exact_contract_geometry(self):
  x,m,c=self.machine();self.assertEqual(len(c['patches']),14)
  self.assertEqual(c['aux_size'],73728);self.assertEqual(m['legacy_core_sha256'],e.LEGACY_SHA)
  self.assertLessEqual(m['extension_used_bytes'],8192);self.assertEqual(len(c['chunks']),3)
if __name__=='__main__':unittest.main()
