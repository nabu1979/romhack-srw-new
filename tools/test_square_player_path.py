# SPDX-License-Identifier: MIT
"""Reproduce the v001 player-input omission with original BOOT/MAP instructions.

This is a bounded input/control-flow diagnostic, not live movement/gameplay.
"""
from pathlib import Path
import unittest
from native_mips import words
from verify_battle_guard import create,DISPATCH,run_to
from resident_loader import sha,ORIGINAL_SHA
import skip_single_press as core

ROOT=Path(__file__).resolve().parent.parent
BOOT=ROOT/'private/inputs/main/identity/BOOT.bin'
MAP=ROOT/'private/research/battle/main_MAP.decompressed'
MAP_SHA='32efe62514e7f78bd99c54489b6818c5bb349445f56fa9a4d74fbd3802beeeab'


def machine(boot,mp,op,ip):
    if sha(boot)!=ORIGINAL_SHA or sha(mp)!=MAP_SHA:raise ValueError('Exact originals required')
    m=create(boot[2048:],mp,op,ip)
    m.code.update(words(mp,0x80116370))
    blob,asm=core.generate();m.code.update(words(blob,core.ENTRY))
    for name,(address,pre)in core.HOOKS.items():
        assert (m.code[address],m.code[address+4])==pre
        m.code[address]=(2<<26)|((asm.labels[name]>>2)&0x3FFFFFF);m.code[address+4]=0
    for off in range(0,core.STATE_END-core.STATE,4):m.put(core.STATE+off,0)
    m.put(core.OVERLAY,1)
    return m


@unittest.skipUnless(BOOT.is_file()and MAP.is_file(),'private originals unavailable')
class PlayerInputOmissionTests(unittest.TestCase):
    def setUp(self):self.boot=BOOT.read_bytes();self.mp=MAP.read_bytes()

    def test_both_menu_choice1_routes_reach_same_player_subroutine(self):
        for ip,call,ret in [(0x80116578,0x801165B0,0x801165B3),
                            (0x80117199,0x801171CA,0x801171CD)]:
            with self.subTest(ip=hex(ip)):
                m=machine(self.boot,self.mp,0x0E,ip)
                m.put(0x80116180,0,1);m.put(0x80100D2C,0,1);m.put(0x800FDE18,1,1)
                run_to(m,5,call+1)
                before=m.get(core.DEPTH)
                run_to(m,0x50,0x801172B4)
                self.assertEqual(m.get(core.DEPTH),before+1)
                self.assertEqual(m.get(core.STACK+before*4),ret)
                self.assertFalse(m.load_hazards)

    def test_player_confirmation_shortcall_top_is_172db(self):
        m=machine(self.boot,self.mp,5,0x801172D9)
        depth=m.get(core.DEPTH)
        run_to(m,0x2A,0x801173D4)
        self.assertEqual(m.get(core.DEPTH),depth+1)
        self.assertEqual(m.get(core.STACK+depth*4),0x801172DB)
        self.assertFalse(m.load_hazards)

    def test_v001_square_repolls_but_circle_reaches_accept_path(self):
        for outer in (0x801165B3,0x801171CD):
            for button,expected in [(0x80,(0x3A,0x801173F5)),(0x20,(0x50,0x8011741A)),
                                    (0x40,(0x0F,0x8011742D))]:
                with self.subTest(outer=hex(outer),button=hex(button)):
                    m=machine(self.boot,self.mp,0x21,0x801173FB)
                    m.put(core.STACK+4,outer);m.put(core.STACK+8,0x801172DB)
                    m.put(0x800FE030,button);m.put(0x800FDE7C,0);m.put(0x800FED60,0,1)
                    # A valid fresh raw Square event is present, nevertheless
                    # no v001 hook checks this player's native21 input handler.
                    if button==0x80:
                        for off,value in [(core.EPOCH,1),(core.EDGE,1),(core.EDGE_VALID,1)]:m.put(core.STATE+off,value)
                    run_to(m,*expected)
                    self.assertIn(0x801367E0,m.executed)
                    self.assertNotIn(0x800BF2A8,m.executed)
                    self.assertEqual(m.get(core.STATE+core.VALID),0)
                    self.assertFalse(m.load_hazards)

if __name__=='__main__':unittest.main()
