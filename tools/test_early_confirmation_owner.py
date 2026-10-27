# SPDX-License-Identifier: MIT
"""Finite owner/VM and actual original remapper tests, not hardware pad timing."""
import unittest
from native_mips import Machine,words
from test_player_decision_boundary import BOOT,MAP
import early_confirmation_buffer as e
import early_confirmation_owner as c
from skip_core import IP,OPCODE,DEPTH,STACK,OVERLAY
BASE,STATE,ES,RETURN=0x8023F2A0,0x80251100,0x80251000,0x81234560
READY,EPOCH,AG=0x80211A04,0x80211A0C,0x80211000

@unittest.skipUnless(BOOT.is_file() and MAP.is_file(),'private originals required')
class OwnerTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.boot=BOOT.read_bytes();cls.mp=MAP.read_bytes();eb,ea=e.generate(BASE,ES)
  cls.blob,cls.a=c.generate((BASE+len(eb)+15)&~15,STATE,ea.labels,ready=READY,epoch=EPOCH,adapter_gen=AG)
  cls.code=words(cls.boot[2048:],0x80030000);cls.code.update(words(cls.mp,0x80116370));cls.code.update(words(eb,BASE));cls.code.update(words(cls.blob,cls.a.base))
 def machine(self,top=0x801165B3):
  m=Machine(self.code,self.a.labels['observe'])
  m.memory.update({0x80030000+i:v for i,v in enumerate(self.boot[2048:])});m.memory.update({0x80116370+i:v for i,v in enumerate(self.mp)})
  for p,n in [(STATE,c.SIZE),(ES,e.STATE_SIZE)]:
   for k in range(n):m.memory[p+k]=0
  for p,v in [(READY,1),(EPOCH,4),(AG,7),(c.OLD+c.OLD_GEN,7),(c.ROOT_FIELD,0x80072540),(OVERLAY,1),(DEPTH,2),(STACK,0x80116000),(STACK+4,top),(IP,0x80117317),(OPCODE,0x0F),(c.PAD,0xFFFFFFFF)]:m.put(p,v)
  # Native configurable mapping: use exact original pure remapper with a
  # known table; these are not invented game IRQ samples.
  for i,v in enumerate([0x10,0x40,0x80,0x20,8,4,2,1,0x800,0x100,0x100000,0x400000,0x800000,0x200000,0x80000,0x40000,0x20000,0x10000,0x8000000,0x1000000,0]):m.put(c.REMAP+i*4,v)
  for i,v in enumerate([0x10,0x40,0x80,0x20,8,4,2,1,0x800,0x100,0x100000,0x400000,0x800000,0x200000,0x80000,0x40000,0x20000,0x10000,0x8000000,0x1000000]):m.put(0x801033F8+i*4,v)
  return m
 def call(self,m,name):
  m.r=[0x12345000+i for i in range(32)];m.r[0]=0;m.r[29]=0x801FF000;m.r[31]=RETURN
  before=list(m.r);hi,lo=m.hi,m.lo;m.pc=self.a.labels[name];m.next_pc=m.pc+4
  for _ in range(20000):
   if m.pc==RETURN:break
   m.step()
  else:self.fail('budget '+hex(m.pc))
  for i in range(32):
   if i!=2:self.assertEqual(m.r[i],before[i],(name,i))
  self.assertEqual((m.hi,m.lo),(hi,lo));self.assertFalse(m.load_hazards)
  return m.r[2]
 def child(self,m):
  m.put(DEPTH,3);m.put(STACK+8,0x80117319);m.put(IP,0x80074223);m.put(OPCODE,0x0F)
 def final(self,m):m.put(DEPTH,2);m.put(IP,0x8011731F);m.put(OPCODE,0x2A)
 def test_child_short_press_latches_and_final_consumes_once_both_callers(self):
  for top in (0x801165B3,0x801171CD):
   m=self.machine(top);self.assertEqual(self.call(m,'observe'),1);self.child(m)
   self.assertEqual(self.call(m,'observe'),1)
   m.put(c.PAD,~0x80&0xFFFFFFFF) # native remapper Square80
   self.assertEqual(self.call(m,'sample'),0x80)
   m.put(c.PAD,0xFFFFFFFF);self.assertEqual(self.call(m,'sample'),0x80)
   self.final(m);self.assertEqual(self.call(m,'consume'),0x80);self.assertEqual(self.call(m,'consume'),0)
 def test_owner_changes_drop_pending_without_native_global_writes(self):
  for p,v in [(c.REMAP+40,99),(c.OUTPUT_TABLE+60,99),(c.ROOT_FIELD,9),(EPOCH,5),(AG,8),(c.OLD+c.OLD_GEN,8),(STACK,99),(STACK+8,99),(READY,0),(OVERLAY,2),(c.REMAP,99)]:
   m=self.machine();self.call(m,'observe');self.child(m);m.put(c.PAD,~0x80&0xFFFFFFFF);self.call(m,'sample');m.put(p,v)
   before={x:m.get(x)for x in (0x800FE030,0x800FDE7C,0x800FE050,0x800FE054,0x800FE058)}
   self.assertEqual(self.call(m,'sample'),0);self.assertEqual(m.get(STATE+c.ACTIVE),0);self.assertEqual(m.get(ES+e.PENDING),0)
   self.assertEqual(before,{x:m.get(x)for x in before})
 def test_unknown_dispatch_reset_and_cancel(self):
  for invalid_ip in (0x80074210,0x8007422B,0x8007422E,0x80074231):
   m=self.machine();self.call(m,'observe');self.child(m);m.put(IP,invalid_ip);self.assertEqual(self.call(m,'observe'),0)
  m=self.machine();self.call(m,'observe');self.child(m);m.put(c.PAD,~0x20&0xFFFFFFFF);self.assertEqual(self.call(m,'sample'),0x20)
  m.put(c.PAD,~0x40&0xFFFFFFFF);self.assertEqual(self.call(m,'sample'),0x40)
  self.final(m);self.assertEqual(self.call(m,'consume'),0x40)
  m=self.machine();self.call(m,'observe');self.call(m,'reset');self.assertEqual(m.get(STATE+c.ACTIVE),0)
 def test_bgm_unchanged_parent_wait_and_initial_held(self):
  m=self.machine();m.put(c.PAD,~0x80&0xFFFFFFFF);self.call(m,'observe')
  m.put(IP,0x8011731A);m.put(OPCODE,0x0A);self.assertEqual(self.call(m,'observe'),1)
  self.assertEqual(self.call(m,'sample'),0);m.put(c.PAD,0xFFFFFFFF);self.call(m,'sample');m.put(c.PAD,~0x80&0xFFFFFFFF);self.call(m,'sample')
  self.final(m);self.assertEqual(self.call(m,'consume'),0x80)

if __name__=='__main__':unittest.main()
