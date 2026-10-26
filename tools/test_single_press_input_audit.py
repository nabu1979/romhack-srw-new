# SPDX-License-Identifier: MIT
"""Input pipeline audit after move-then-attack report; no live UI reproduction.

Actual BOOT frame input instructions incl both DCCFC calls and remapper.
BIOS-read result is explicitly supplied; BIOS/physical controller not executed.
"""
import unittest
from native_mips import Machine, words
from test_skip_single_press import BOOT, run
from skip_single_press import *

@unittest.skipUnless(BOOT.is_file(), 'private original unavailable')
class InputPipelineAudit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.boot=BOOT.read_bytes(); assert sha(cls.boot)==ORIGINAL_SHA
        cls.native=words(cls.boot[2048:],0x80030000)
        core,a=generate(); cls.patched=dict(cls.native);cls.patched.update(words(core,ENTRY))
        address,pre=HOOKS['raw']; assert (cls.native[address],cls.native[address+4])==pre
        cls.patched[address]=(2<<26)|((a.labels['raw']>>2)&0x3ffffff)
        cls.patched[address+4]=0

    def frame(self, previous=0, current=0x80, patched=True):
        m=Machine(self.patched if patched else self.native,0x80031F6C)
        for i,v in enumerate(self.boot[2048:]):m.memory[0x80030000+i]=v
        for address in range(STATE,STATE_END):m.memory[address]=0
        m.r[29]=0x801FF000; m.r[31]=0x81234560
        m.pc=0x800DCC54; m.next_pc=m.pc+4
        run(m,0x81234560,3000)  # actual native default remap initializer
        m.pc=0x80031F6C; m.next_pc=m.pc+4; m.r[2]=current
        m.put(HELD,previous);m.put(0x800FDE7C,0)
        for ptr in (0x800FE050,0x800FEBF0):
            for off in (0,4,8):m.put(ptr+off,0)
        m.put(0x8011618C,24);m.put(0x800FDDB0,4)
        run(m,0x80031FCC,3000)
        return m

    def test_both_native_frame_calls_do_not_erase_square_edge(self):
        m=self.frame();n=self.frame(patched=False)
        self.assertEqual(m.r,n.r)
        for address in (HELD,0x800FDE7C,0x800FDEE0,0x800FE030):
            self.assertEqual(m.get(address),n.get(address))
        self.assertEqual(m.get(HELD),0x80)
        self.assertEqual(m.get(0x800FE030),0x80)
        self.assertEqual(m.get(STATE+EPOCH),1)
        self.assertEqual(m.get(STATE+EDGE_VALID),1)
        self.assertEqual(m.get(STATE+EDGE),1)
        self.assertEqual(m.executed.count(HOOKS['raw'][0]),2)
        self.assertFalse(m.load_hazards)

    def test_actual_prelude_fffb_subcall_loses_stage3_receipt(self):
        # Synthetic legal dynamic script target; no claim this is live battle's
        # target. Execute actual70 FFFB and dispatcher, not a fabricated jump.
        from verify_battle_guard import create, DISPATCH
        from pathlib import Path
        mp=(BOOT.parents[3]/'research/battle/main_MAP.decompressed').read_bytes()
        m=create(self.boot[2048:],mp,0x70,0x80074031)
        core,a=generate();m.code.update(words(core,ENTRY))
        for name,(address,pre) in HOOKS.items():
            m.code[address]=(2<<26)|((a.labels[name]>>2)&0x3ffffff)
            m.code[address+4]=0
        for address in range(STATE,STATE_END):m.memory[address]=0
        for off,val in [(GEN,7),(REQUEST_GEN,7),(VALID,1),(STAGE,3)]:m.put(STATE+off,val)
        m.put(OVERLAY,1)
        root=0x80160000;m.put(0x8007253C,root);m.put(root+0x110,0)
        target=0x801E0400;m.put(0x80101754,target);m.put(target,8,1)
        for _ in range(3000):
            m.step()
            if m.pc==DISPATCH and m.get(IP)==target+1:break
        else:self.fail('actual70 did not transfer to dynamic script')
        self.assertEqual(m.get(STACK+3*4),0x80074033)
        self.assertEqual(m.get(DEPTH),4)
        self.assertEqual(m.get(STATE+VALID),1)
        run(m,DISPATCH+12,3000)
        self.assertEqual(m.get(STATE+VALID),0)
        self.assertEqual(m.get(STATE+STAGE),0)
        self.assertFalse(m.load_hazards)

    def test_unrelated_native93_consumes_receipt_before_context_check(self):
        # Independently isolate branch-hook bug even if dispatch is repaired.
        # This is a synthetic child context, not evidence the live child uses93.
        from verify_battle_guard import create
        mp=(BOOT.parents[3]/'research/battle/main_MAP.decompressed').read_bytes()
        target=0x801E0400
        m=create(self.boot[2048:],mp,0x93,target+1)
        core,a=generate();m.code.update(words(core,ENTRY))
        address,pre=HOOKS['branch'];m.code[address]=(2<<26)|((a.labels['branch']>>2)&0x3ffffff)
        m.code[address+4]=0
        for address in range(STATE,STATE_END):m.memory[address]=0
        for off,val in [(GEN,7),(REQUEST_GEN,7),(VALID,1),(STAGE,3)]:m.put(STATE+off,val)
        m.put(OVERLAY,1);m.put(DEPTH,4);m.put(STACK+12,0x80074033)
        m.put(target,0x93,1);m.put(target+1,3,1);m.put(target+2,0,1)
        m.pc=HOOKS['branch'][0];m.next_pc=m.pc+4;m.r[31]=0x81234560
        run(m,0x81234560,3000)
        self.assertEqual(m.get(IP),target+4)  # original93 still executed
        self.assertEqual(m.get(STATE+VALID),0)
        self.assertEqual(m.get(STATE+STAGE),3)
        self.assertFalse(m.load_hazards)

    def test_held_not_rising_is_deliberately_not_accepted(self):
        m=self.frame(previous=0x80)
        self.assertEqual(m.get(STATE+EPOCH),1)
        self.assertEqual(m.get(STATE+EDGE_VALID),0)

if __name__=='__main__':unittest.main()
