# SPDX-License-Identifier: MIT
"""Original NEW mapped sampling/decision ABI; no proposed hook implementation."""
import unittest
from native_mips import Machine,words
from resident_loader import ORIGINAL_SHA,sha
import test_single_press_input_audit as pipeline
from test_player_decision_boundary import BOOT,MAP

RETURN=0x81234560

def run(m,stop,budget=3000):
    for _ in range(budget):
        if m.pc==stop:return
        m.step()
    raise AssertionError('budget '+hex(m.pc))

def decision(edge,held=0,inject=False,mode=1):
    boot,mp=BOOT.read_bytes(),MAP.read_bytes()
    assert sha(boot)==ORIGINAL_SHA
    m=Machine(words(boot[2048:],0x80030000),0x80138184)
    m.code.update(words(mp,0x80116370))
    m.memory.update({0x80030000+i:v for i,v in enumerate(boot[2048:])})
    m.memory.update({0x80116370+i:v for i,v in enumerate(mp)})
    m.r[29]=0x801FF000;m.r[31]=RETURN
    m.put(0x800FDC48,0x8011731D);m.put(0x8011731E,mode,1)
    m.put(0x800FE030,edge);m.put(0x800FDE7C,held)
    if inject:
        run(m,0x801381CC)
        m.r[4]|=0x20  # Explicit diagnostic local-register intervention only.
    run(m,RETURN)
    assert not m.load_hazards
    return m

@unittest.skipUnless(BOOT.is_file()and MAP.is_file(),'private originals unavailable')
class MappedInputAudit(unittest.TestCase):
    def test_later_handler_inputbank_mode_and_native_return_abi(self):
        for key,code in [(0,0x5004),(0x20,0x5000),(0x40,0x5002),(0x80,0x5004),(0x60,0x5000)]:
            with self.subTest(key=key):
                m=decision(key,held=0)
                self.assertEqual(m.r[2],code)
                self.assertEqual(m.get(0x800FDC48),0x8011731F)
                self.assertEqual(m.r[4],key);self.assertEqual(m.r[6],1)
                self.assertEqual(m.get(0x800FE030),key)
        self.assertEqual(decision(0,held=0x20,mode=0x41).r[2],0x5000)
        self.assertEqual(decision(0,held=0x20,mode=1).r[2],0x5004)
    def test_local_square_plus_circle_replays_full_native_semantics(self):
        m=decision(0x80,held=0x80,inject=True)
        n=decision(0xA0,held=0x80)
        self.assertEqual(m.r,n.r)
        n.put(0x800FE030,0x80)
        self.assertEqual(m.memory,n.memory)
        self.assertEqual(m.r[2],0x5000);self.assertEqual(m.r[3],0)
        # a0 naturally retainsA0, not20: don't claim identical full register
        # state to a physicalCircle-only input; control result is equivalent.
        self.assertEqual(m.r[4],0xA0)
    def test_original_mapped_bank_can_repeat_without_new_physical_edge(self):
        pipeline.InputPipelineAudit.setUpClass()
        helper=pipeline.InputPipelineAudit()
        m=helper.frame(current=0,patched=False)
        m.put(0x8011618C,2);m.put(0x800FDDB0,1)
        m.put(0x800FEBF0,0x80)  # UI-selectable repeat mask, explicit fixture.
        rows=[]
        for raw in (0,0x80,0x80,0x80,0x80,0):
            m.pc=0x80031F6C;m.next_pc=m.pc+4;m.r[2]=raw
            run(m,0x80031FCC)
            rows.append((m.get(0x800FDE7C)&0xffff,m.get(0x800FE030)&0xffff))
        self.assertEqual(rows,[(0,0),(0x80,0x80),(0x80,0),(0x80,0x80),(0x80,0x80),(0,0)])
        self.assertFalse(m.load_hazards)
    def test_native_remapping_not_raw_identity_controls_logical_square(self):
        pipeline.InputPipelineAudit.setUpClass();helper=pipeline.InputPipelineAudit()
        m=helper.frame(current=0,patched=False)
        m.put(0x801033F8+2*4,0x20)  # map raw80 row to logical20, explicit fixture
        m.pc=0x80031F6C;m.next_pc=m.pc+4;m.r[2]=0x80
        run(m,0x80031FCC)
        self.assertEqual(m.get(0x800FDE14)&0xffff,0x80)
        self.assertEqual(m.get(0x800FDE7C)&0xffff,0x20)
        self.assertEqual(m.get(0x800FE030)&0xffff,0x20)

if __name__=='__main__':unittest.main()
