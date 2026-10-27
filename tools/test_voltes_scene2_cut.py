# SPDX-License-Identifier: MIT
"""Scoped wrapper checks using private white-boundary snapshots.
Input/graphics rendering and simultaneous SPU/DMA are not executed here.
"""
from pathlib import Path
import hashlib,unittest
from native_mips import Machine,words
import skip_full_resident as full
import skip_component_layout as layout
import voltes_scene2_cut as cut
ROOT=Path(__file__).resolve().parents[1]
STATE=ROOT/'private/user_states/voltes-white-20261027T0551/state1.ram'
BASE=full.generate()[1]['components']['voltes_scene2_cut']['base']
@unittest.skipUnless(STATE.is_file(),'private white-boundary snapshot unavailable')
class ScopedCutTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.ram=STATE.read_bytes();cls.core,cls.manifest=full.generate()
  cls.blob,cls.asm=cut.generate(BASE,cls.manifest['components']['asset_preflight']['labels']['crc'])
  assert cls.core[BASE-layout.CODE:BASE-layout.CODE+len(cls.blob)]==cls.blob
 def fixture(self):
  code=words(self.core,layout.CODE);code.update(words(self.blob,BASE))
  m=Machine(code,BASE);m.memory={0x80000000+i:b for i,b in enumerate(self.ram[:0x200000])}
  m.memory.update({layout.CODE+i:b for i,b in enumerate(self.core)})
  return m
 def call(self,m):
  r=[0x11110000+i*0x101 for i in range(32)];r[0]=0
  r[4]=0x80069504;r[5]=cut.SITE;r[6]=12;r[29]=0x801ff000;r[31]=0x800E8EAC
  m.r=r[:];m.hi=0xABC;m.lo=0xDEF;m.pc=BASE;m.next_pc=BASE+4;m.pending_load=None;m.writes=[];m.executed=[];m.load_hazards=[]
  while m.pc not in(cut.ORIGINAL,r[31]):
   self.assertLess(len(m.executed),200000);m.step()
  self.assertFalse(m.load_hazards);self.assertEqual((m.hi,m.lo),(0xABC,0xDEF))
  expected=r[:]
  if m.pc==r[31]:expected[2]=cut.TARGET
  self.assertEqual(m.r,expected)
  self.assertTrue(all(r[29]-cut.FRAME<=a<a+n<=r[29] for a,n,_ in m.writes))
  return m.pc==r[31]
 def test_exact_animation_branch_and_immutable_sources(self):
  m=self.fixture();self.assertTrue(self.call(m))
  for address,n,_ in cut.SOURCES:self.assertEqual(bytes(m.get(address+i,1)for i in range(n)),self.ram[address&0x7fffff:(address&0x7fffff)+n])
  # No task/script/white/voice flag mutation; only result pointer changes.
  self.assertEqual(m.get(0x800695F4),int.from_bytes(self.ram[0x695f4:0x695f8],'little'))
 def test_episode_scenario_and_VM_caller_do_not_restrict_animation(self):
  m=self.fixture()
  for address,width in ((0x8007253C,4),(0x800FDC48,4),(0x800FDC4C,4),(0x800FDCF4,4),(0x800FDCA8,4),(0x800FDCAC,4),(0x800FEC0F,1),(0x80101750,4)):
   m.put(address,m.get(address,width)^1,width)
  m.put(0x801E0010,m.get(0x801E0010,1)^1,1)
  self.assertTrue(self.call(m))
 def test_every_identity_guard_falls_back(self):
  m=self.fixture()
  for address,value,width in cut.GUARDS:
   with self.subTest(address=hex(address)):
    original=m.get(address,width);self.assertEqual(original,value)
    m.put(address,value^1,width);self.assertFalse(self.call(m));m.put(address,original,width)
 def test_native_tick_range_keeps_white_wait_across_callbacks(self):
  m=self.fixture()
  for ticks in (0,20,255):
   m.put(cut.TICKS,ticks,1);self.assertFalse(self.call(m))
  for ticks in (1,2,19):
   m.put(cut.TICKS,ticks,1);self.assertTrue(self.call(m))
 def test_complete_source_crc_rejects_change(self):
  m=self.fixture()
  for address,n,_ in cut.SOURCES:
   p=address+n-1;v=m.get(p,1);m.put(p,v^1,1)
   self.assertFalse(self.call(m));m.put(p,v,1)
 def test_unknown_call_abi_is_transparent(self):
  m=self.fixture()
  # Explicit entry adapters outside the known operand/site/task/return boundary.
  for offset in (4,5,6,31):
   m.r=[0]*32;m.r[4]=0x80069504;m.r[5]=cut.SITE;m.r[6]=12;m.r[29]=0x801ff000;m.r[31]=0x800E8EAC;m.r[offset]^=4
   r=m.r[:];m.pc=BASE;m.next_pc=BASE+4;m.pending_load=None;m.writes=[];m.load_hazards=[];m.hi=7;m.lo=9
   for _ in range(500):
    if m.pc==cut.ORIGINAL:break
    m.step()
   else:self.fail('unknown call did not fallback')
   self.assertEqual(m.r,r);self.assertEqual((m.hi,m.lo),(7,9));self.assertFalse(m.load_hazards)
 def test_original_dispatch_to_original_scene3_preparation(self):
  m=self.fixture();boot=(ROOT/'private/inputs/main/identity/BOOT.bin').read_bytes()[2048:]
  m.code.update(words(boot,0x80030000));m.put(cut.HOOK,BASE)
  # Explicit boundary at normal graphics opcode dispatch; original task F0 stays unchanged.
  m.r[18]=0x80069504;m.r[22]=cut.HOOK-0x20*4;m.r[5]=cut.SITE-1;m.r[29]=0x801ff000
  m.put(0x800FEB96,0,2);m.pc=0x800E8E88;m.next_pc=m.pc+4;m.pending_load=None
  m.executed=[];m.writes=[]
  for _ in range(200000):
   if m.pc==cut.ORIGINAL:break
   m.step()
  else:self.fail('original scene3 resource entry not reached')
  self.assertEqual(m.r[4],0x80069504);self.assertEqual(m.r[5],cut.TARGET+1)
  self.assertEqual(m.r[6],0x18);self.assertEqual(m.r[31],0x800E8EAC)
  self.assertEqual(m.get(0x800FEB96,1),0);self.assertFalse(m.load_hazards)
  self.assertTrue(all(0x801ff000-cut.FRAME<=a<a+n<=0x801ff000 for a,n,_ in m.writes))
if __name__=='__main__':unittest.main()
