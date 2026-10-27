# SPDX-License-Identifier: MIT
"""Linked early-input wrappers, original BOOT MIPS and actual remapper.

Uses the final v010 private profile, not dummy component destinations. Pre-call
checks STOP at original native callee entry: no CD/SPU completion or actual pad
IRQ is simulated. Postdecode executes actual 322F4; FlushCache is an explicitly
clobbering callback fixture, NOT an instruction-cache/hardware validation.
"""
import json,unittest
from pathlib import Path
from native_mips import Machine,words
from test_player_decision_boundary import BOOT,MAP
import early_input_extension as ext
import early_confirmation_hooks as h
import early_confirmation_owner as o
import early_confirmation_buffer as e
from skip_core import IP,OPCODE,DEPTH,STACK,OVERLAY
from map_postdecode_hook import PATCH
ROOT=Path(__file__).resolve().parents[1]
PROFILE=ROOT/'private/builds/integrated-v010-20261027/actual-embedded/music_profile.json'
SP,STOP=0x801FF000,0x81234560
class CPU(Machine):
 def step(self):
  w=self.code[self.pc]
  if w>>26==0 and w&63 in(17,19):
   pc=self.pc;value=self.r[(w>>21)&31];fn=w&63;self.code[pc]=0
   try:super().step()
   finally:self.code[pc]=w
   if fn==17:self.hi=value
   else:self.lo=value
   return
  super().step()
def run(m,stop,budget=30000):
 for _ in range(budget):
  if m.pc==stop:return
  m.step()
 raise AssertionError('budget '+hex(m.pc))
@unittest.skipUnless(BOOT.is_file()and MAP.is_file()and PROFILE.is_file(),'private originals/final v010 profile unavailable')
class HookTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.boot=BOOT.read_bytes();cls.mp=MAP.read_bytes();p=json.loads(PROFILE.read_text())
  cls.image,cls.man=ext.generate(p['catalog'],{int(k):v for k,v in p['directory_words'].items()},p['revision'])
  cls.labels=cls.man['components']['hooks']['labels'];cls.owner=cls.man['components']['owner']['labels']
  cls.native=words(cls.boot[2048:],0x80030000);cls.native.update(words(cls.mp,0x80116370))
  cls.code=dict(cls.native);cls.code.update(words(cls.image[:65536],0x80200000));cls.code.update(words(cls.image[65536:],ext.music.BASE))
  cls.legacy=cls.man['legacy_music']['legacy_layout']['components']['mapped_adapter']['labels']['player']
 def machine(self):
  m=CPU(self.code,0)
  m.memory.update({0x80030000+i:v for i,v in enumerate(self.boot[2048:])});m.memory.update({0x80116370+i:v for i,v in enumerate(self.mp)})
  for p in range(ext.STATE,ext.END):m.memory[p]=0
  for p,v in [(ext.INSTALLED,1),(0x80211A04,1),(0x80211A0C,4),(0x80211000,7),(o.OLD+o.OLD_GEN,7),(o.ROOT_FIELD,0x80072540),(OVERLAY,1),(DEPTH,2),(STACK,0x80116000),(STACK+4,0x801165B3),(IP,0x80117317),(OPCODE,0x0F),(o.PAD,0xFFFFFFFF)]:m.put(p,v)
  self.regs(m);m.pc=0x800DCC54;m.next_pc=m.pc+4;run(m,STOP) # REAL original mapping initializer
  return m
 def regs(self,m):
  m.r=[0xA1230000+i*17 for i in range(32)];m.r[0]=0;m.r[29]=SP;m.r[31]=STOP;m.hi=0x13579BDF;m.lo=0x2468ACE0;m.pending_load=None
 def call_owner(self,m,name):
  self.regs(m);m.pc=self.owner[name];m.next_pc=m.pc+4;run(m,STOP)
 def active(self,m):
  self.call_owner(m,'observe');self.assertEqual(m.get(ext.OWNER+o.ACTIVE),1)
  m.put(DEPTH,3);m.put(STACK+8,0x80117319);m.put(IP,0x80074223);m.put(OPCODE,0x0F)
 def test_all_precalls_original_entry_abi_noowner_and_owned_sample(self):
  for active in(False,True):
   for name,(site,target) in h.PRECALLS.items():
    with self.subTest(active=active,name=name):
     m=self.machine()
     if active:self.active(m);m.put(o.PAD,~0x80&0xFFFFFFFF)
     self.regs(m);m.pc=site;m.next_pc=site+4
     n=CPU(self.native,site,m.r);n.memory=dict(m.memory);n.hi=m.hi;n.lo=m.lo
     run(n,target)
     m.code[site]=0x0C000000|((self.labels[name]>>2)&0x3FFFFFF)
     before=dict(m.memory);m.writes=[];run(m,target)
     self.assertEqual(m.r,n.r);self.assertEqual((m.hi,m.lo),(n.hi,n.lo));self.assertFalse(m.load_hazards)
     clean=lambda d:{a:v for a,v in d.items()if not(ext.STATE<=a<ext.END or SP-512<=a<SP)}
     self.assertEqual(clean(m.memory),clean(before));self.assertEqual(m.pc,target)
     self.assertEqual(m.get(ext.STATE+e.PENDING),0x80 if active else 0)
     self.assertNotIn(target,m.executed[-2:]) # original native operation has NOT been executed
     for addr,size,_ in m.writes:self.assertTrue(ext.STATE<=addr and addr+size<=ext.END or SP-512<=addr and addr+size<=SP)
 def test_multiple_wait_sites_do_not_duplicate_edge_or_touch_native_input(self):
  m=self.machine();self.active(m)
  for held in(0x80,0x80,0,0):
   m.put(o.PAD,~held&0xFFFFFFFF)
   for name,(_,target)in h.PRECALLS.items():
    self.regs(m);m.pc=self.labels[name];m.next_pc=m.pc+4;run(m,target)
    self.assertEqual(m.get(ext.STATE+e.PENDING),0x80)
  self.assertEqual(m.get(0x800FE030),0);self.assertEqual(m.get(0x800FDE7C),0)
 def postdecode(self,ready=1,changed=False):
  m=self.machine();m.put(0x80211A04,ready)
  oldjump=0x08000000|((self.legacy>>2)&0x3FFFFFF);m.put(PATCH,oldjump^(4 if changed else 0));m.put(PATCH+4,0)
  m.put(0x80030A78,0x801DA000);m.put(0x80030A7C,64)
  for p in range(0x801DA000,0x801DA040,4):m.put(p,0xDEADBEEF)
  self.regs(m);n=CPU(self.native,0x800322F4,m.r);n.memory=dict(m.memory);n.hi=m.hi;n.lo=m.lo;run(n,STOP)
  m.pc=self.labels['postdecode'];m.next_pc=m.pc+4;flushes=0;calls=0
  for _ in range(30000):
   if m.pc==STOP:break
   if m.pc==0x800322F4:calls+=1
   if m.pc==0x8005748C:
    flushes+=1;ret=m.r[31]
    for i in list(range(1,16))+[24,25]:m.r[i]=0xB1230000+i
    m.hi=0xFFEEDDCC;m.lo=0x11223344;m.pc=ret;m.next_pc=ret+4;continue
   m.step()
  else:self.fail('postdecode budget')
  self.assertEqual(calls,1);self.assertEqual(m.r,n.r);self.assertEqual((m.hi,m.lo),(n.hi,n.lo));self.assertFalse(m.load_hazards)
  accepted=ready==1 and not changed;self.assertEqual(flushes,int(accepted));self.assertEqual(m.get(ext.INSTALLED),int(accepted))
  expected=(0x08000000|((self.labels['player']>>2)&0x3FFFFFF))if accepted else(oldjump^(4 if changed else 0))
  self.assertEqual(m.get(PATCH),expected);self.assertEqual(m.get(PATCH+4),0)
  clean=lambda d:{a:v for a,v in d.items()if not(ext.INSTALLED<=a<ext.INSTALLED+4 or PATCH<=a<PATCH+4 or SP-512<=a<SP)}
  self.assertEqual(clean(m.memory),clean(n.memory))
 def test_postdecode_original_zero_once_then_install(self):self.postdecode()
 def test_postdecode_notready_does_not_overwrite(self):self.postdecode(ready=0)
 def test_postdecode_changed_preimage_does_not_overwrite(self):self.postdecode(changed=True)
if __name__=='__main__':unittest.main()
