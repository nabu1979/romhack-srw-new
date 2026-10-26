# SPDX-License-Identifier: MIT
"""Bounded bytecode/VM path test with enumerated UI/audio substitutes.

Real BOOT/MAP bytes and real VM control flow, including waits/return. Stubs do
NOT prove UI effects or gameplay. Stops before the substantive combat setup.
"""
import unittest
from pathlib import Path
from native_mips import words
from verify_battle_guard import create,DISPATCH
from resident_loader import sha,ORIGINAL_SHA
from skip_single_press import *

ROOT=Path(__file__).resolve().parent.parent
BOOT=ROOT/'private/inputs/main/identity/BOOT.bin'
MAP=ROOT/'private/research/battle/main_MAP.decompressed'
MAP_SHA='32efe62514e7f78bd99c54489b6818c5bb349445f56fa9a4d74fbd3802beeeab'
FRAME_ENTRY=0x800B6E90
RETURN=0x80FFFFF0
# Each UI substitute returns the existing handler's control-flow code. Sound/
# formatting return values are unused. No VM dispatcher/choice/wait/return stub.
STUBS={
    0x80050E00:('poll UI formatting',0),
    0x80034DFC:('sound effect',0),
    0x800DFDF4:('menu window action0; native return800DFF00',0x6002),
    0x800E2B5C:('menu window action3; native return800E3214',0x6002),
    0x800BEDB0:('0E00 UI effects omitted; native return800BF078',0x6002),
}


def check_confirmation_path(boot,mp,result_byte=1,core_module=None):
    if sha(boot)!=ORIGINAL_SHA or sha(mp)!=MAP_SHA:raise ValueError('Exact BOOT/MAP required')
    m=create(boot[2048:],mp,0x0E,0x801174D4)
    m.code.update(words(mp,0x80116370))
    core,a=(core_module.generate() if core_module else generate());m.code.update(words(core,ENTRY))
    for name,(address,pre) in HOOKS.items():
        assert (m.code[address],m.code[address+4])==pre
        m.code[address]=(2<<26)|((a.labels[name]>>2)&0x3FFFFFF);m.code[address+4]=0
    # Authenticate each substituted control-flow return against original bytes.
    for address in (0x800DFF00,0x800E3214,0x800BF078):
        assert m.code[address]==0x34026002
    assert m.code[0x800BF280]==0x3C028010  # formatter v0 overwritten before use
    assert m.code[0x800C0C88]==0x34026002  # sound v0 overwritten before return
    for address,(description,result)in STUBS.items():
        m.code[address]=0x03E00008  # jr ra
        m.code[address+4]=0x34020000|result  # ori v0,zero,result (delay slot)
    for offset in range(0,STATE_END-STATE,4):m.put(STATE+offset,0)
    for offset,value in [(GEN,7),(EPOCH,1),(EDGE,1),(EDGE_VALID,1)]:m.put(STATE+offset,value)
    m.put(OVERLAY,1);m.put(STACK+8,0x80116F71)
    m.put(0x80116180,0,1);m.put(0x80100D2C,0,1);m.put(0x800FDE18,0,1)
    m.put(0x800FE030,0);m.put(0x800FEBEC,0)
    m.put(0x800FE028,result_byte,1)  # Explicit result branch state supplied at opcode12.
    boundaries=[];stub_calls=[];frames=0
    m.pc=FRAME_ENTRY;m.next_pc=m.pc+4
    for _ in range(100000):
        if m.pc==RETURN:
            frames+=1
            if frames>150:raise AssertionError('frame budget')
            # External game frame scheduler omitted; re-enter native VM frame
            # without changing its IP/opcode/counter/stack/receipt.
            m.put(0x800FE030,0);m.put(HELD,0)
            m.pc=FRAME_ENTRY;m.next_pc=m.pc+4;m.r[31]=RETURN
        if m.pc==DISPATCH:
            point=(m.get(OPCODE),m.get(IP))
            if not boundaries or boundaries[-1]!=point:boundaries.append(point)
            if point==(0x39,0x80116F8E):
                return m,dict(frames_returned=frames,boundaries=boundaries,
                              stub_calls=stub_calls,instructions=len(m.executed))
        if m.pc in STUBS:stub_calls.append(m.pc)
        m.step()
    raise AssertionError('instruction budget')


@unittest.skipUnless(BOOT.is_file() and MAP.is_file(),'private originals unavailable')
class NativeBytecodePathTests(unittest.TestCase):
    def test_native_confirmation_close_wait_return_to_combat_setup(self):
        m,result=check_confirmation_path(BOOT.read_bytes(),MAP.read_bytes())
        self.assertEqual(m.get(STATE+VALID),1)
        self.assertEqual(m.get(STATE+STAGE),1)
        self.assertEqual(m.get(DEPTH),2)
        self.assertEqual(m.get(CONDITION),0xA5A5A5A1)
        self.assertFalse(m.load_hazards)
        self.assertIn(0x800B72CC,m.executed)
        self.assertGreaterEqual(result['frames_returned'],119)
        self.assertLessEqual(result['frames_returned'],125)
        self.assertEqual(result['frames_returned'],119)
        self.assertEqual(result['boundaries'],[(0x0E,0x801174D4),(0x0F,0x801174E2),
                         (0x0E,0x801174E5),(0x12,0x80117519),(0x0E,0x8011753E),
                         (0x0E,0x80117542),(0x0A,0x80117546),(0x0C,0x80117549),
                         (0x0E,0x8011754C),(0x08,0x8011754F),(0x03,0x80116F72),
                         (0x39,0x80116F8E)])
        self.assertIn((0x0E,0x801174E5),result['boundaries'])  # actual selectedchoice reader
        self.assertIn((0x12,0x80117519),result['boundaries'])
        self.assertIn((8,0x8011754F),result['boundaries'])
        self.assertIn((3,0x80116F72),result['boundaries'])
        self.assertEqual(result['boundaries'][-1],(0x39,0x80116F8E))
        self.assertTrue(set(result['stub_calls']).issubset(STUBS))

if __name__=='__main__':unittest.main()
