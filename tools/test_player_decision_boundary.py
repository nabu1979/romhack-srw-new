# SPDX-License-Identifier: MIT
"""Actual later player decision branch; not a rendered-screen identification."""
import unittest
from pathlib import Path
from native_mips import words
from verify_battle_guard import create,DISPATCH
import skip_single_press_v2 as v
ROOT=Path(__file__).resolve().parent.parent
BOOT=ROOT/'private/inputs/main/identity/BOOT.bin'
MAP=ROOT/'private/research/battle/main_MAP.decompressed'

def check():
 b=BOOT.read_bytes();p=MAP.read_bytes()
 assert v.sha(b)==v.ORIGINAL_SHA
 assert v.sha(p)=='32efe62514e7f78bd99c54489b6818c5bb349445f56fa9a4d74fbd3802beeeab'
 out=[]
 for patched in(False,True):
  for key,expected in [(0,(0x0a,0x8011731a)),(0x20,(5,0x80117332)),(0x40,(0x39,0x80117326)),(0x80,(0x0a,0x8011731a))]:
   m=create(b[2048:],p,0x2a,0x8011731d);m.code.update(words(p,0x80116370));m.put(0x800fe030,key)
   if patched:
    core,a=v.generate();m.code.update(words(core,v.ENTRY))
    for name,(addr,pre)in v.HOOKS.items():
     assert(m.code[addr],m.code[addr+4])==pre
     m.code[addr]=(2<<26)|((a.labels[name]>>2)&0x3ffffff);m.code[addr+4]=0
    for addr in range(v.STATE,v.STATE_END):m.memory[addr]=0
    for off,value in [(v.EPOCH,1),(v.EDGE,1),(v.EDGE_VALID,1),(v.GEN,7)]:m.put(v.STATE+off,value)
    m.put(v.OVERLAY,1)
   for _ in range(2000):
    m.step()
    if m.pc==DISPATCH:break
   else:raise AssertionError('boundary budget')
   got=(m.get(v.OPCODE),m.get(v.IP));assert got==expected
   assert not m.load_hazards
   if patched:assert m.get(v.STATE+v.VALID)==0
   out.append({'v002':patched,'mapped_input':hex(key),'next_opcode':hex(got[0]),'next_operand_ip':hex(got[1]),'instructions':len(m.executed),'load_delay_hazards':0})
 return out

@unittest.skipUnless(BOOT.is_file()and MAP.is_file(),'private originals unavailable')
class PlayerDecisionBoundary(unittest.TestCase):
 def test_later_circle_cancel_square_and_no_input_original_and_v002(self):self.assertEqual(len(check()),8)
if __name__=='__main__':unittest.main()
