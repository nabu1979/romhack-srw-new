# SPDX-License-Identifier: MIT
"""Native21 differential tests for the v2 player Square confirmation wrapper."""
from pathlib import Path
import unittest
from native_mips import Machine,words
from verify_battle_guard import DISPATCH,run_to
from resident_loader import sha,ORIGINAL_SHA
import skip_single_press_v2 as c

ROOT=Path(__file__).resolve().parent.parent
BOOT=ROOT/'private/inputs/main/identity/BOOT.bin'
MAP=ROOT/'private/research/battle/main_MAP.decompressed'
NATIVE=0x801367E0
STOP=0x81234560
SP=0x801FF000


def run(m,stop=STOP):
    for _ in range(2000):
        if m.pc==stop:return
        m.step()
    raise AssertionError('budget')


def clean(memory):
    return {a:v for a,v in memory.items()if not(c.STATE<=a<c.STATE_END or SP-c.FRAME<=a<SP)}


@unittest.skipUnless(BOOT.is_file()and MAP.is_file(),'private originals unavailable')
class PlayerRepairTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.boot=BOOT.read_bytes();cls.mp=MAP.read_bytes()
        assert sha(cls.boot)==ORIGINAL_SHA
        assert sha(cls.mp)=='32efe62514e7f78bd99c54489b6818c5bb349445f56fa9a4d74fbd3802beeeab'
        cls.native=words(cls.boot[2048:],0x80030000);cls.native.update(words(cls.mp,0x80116370))
        core,cls.asm=c.generate()
        cls.code=dict(cls.native);cls.code.update(words(core,c.ENTRY))
        for name,(address,preimage)in c.HOOKS.items():
            assert (cls.code[address],cls.code[address+4])==preimage
            cls.code[address]=(2<<26)|((cls.asm.labels[name]>>2)&0x3FFFFFF)
            cls.code[address+4]=0
        assert 'player'in cls.asm.labels,'v2 player wrapper must be present'

    def machine(self,outer=0x801165B3):
        regs=[0x12340000+i*0x101 for i in range(32)]
        regs[0],regs[29],regs[31]=0,SP,STOP
        m=Machine(self.code,self.asm.labels['player'],regs)
        for offset in range(0,c.STATE_END-c.STATE,4):m.put(c.STATE+offset,0)
        for offset,value in [(c.EPOCH,11),(c.EDGE,11),(c.EDGE_VALID,1),(c.GEN,7)]:m.put(c.STATE+offset,value)
        for address,value in [(c.IP,0x801173FB),(c.OPCODE,0x21),(c.DEPTH,3),(c.OVERLAY,1),
                              (0x800FE030,0x80),(0x800FDE7C,0x80)]:m.put(address,value)
        m.put(0x800FED60,0,1)
        for i in range(16):m.put(c.STACK+4*i,0x80116500+4*i)
        m.put(c.STACK+4,outer);m.put(c.STACK+8,0x801172DB)
        return m

    def baseline(self,m):
        n=Machine(self.native,NATIVE,m.r);n.memory=dict(m.memory);return n

    def frame_input(self,m,previous,current,initialize=True):
        self.vm_data(m)
        if initialize:
            m.pc=0x800DCC54;m.next_pc=m.pc+4;m.r[31]=STOP
            run(m)
            for off in (c.EPOCH,c.EDGE,c.USED,c.EDGE_VALID):m.put(c.STATE+off,0)
        m.put(c.HELD,previous);m.put(0x800FDE7C,previous)
        for ptr in (0x800FE050,0x800FEBF0):
            for off in (0,4,8):m.put(ptr+off,0)
        m.pc=0x80031F6C;m.next_pc=m.pc+4;m.r[2]=current
        run(m,0x80031FCC)

    def test_actual_native_raw_remap_frame_then_player_same_sample(self):
        for case in ('fresh','held','release','expired'):
            with self.subTest(case=case):
                m=self.machine()
                self.frame_input(m,0 if case in ('fresh','expired')else 0x80,
                                 0 if case=='release'else 0x80)
                if case=='expired':self.frame_input(m,0x80,0x80,initialize=False)
                self.assertEqual(m.get(c.STATE+c.EDGE_VALID),int(case=='fresh'))
                m.pc=self.asm.labels['player'];m.next_pc=m.pc+4;m.r[31]=STOP
                run(m)
                self.assertEqual(m.get(c.STATE+c.VALID),int(case=='fresh'))
                self.assertEqual(m.get(c.STATE+c.EPOCH),2 if case=='expired'else 1)
                self.assertEqual(m.r[2],0x5002 if case=='fresh'else 0)
                self.assertFalse(m.load_hazards)

    def test_square_native_circle_equivalence_both_outer_routes(self):
        for outer in (0x801165B3,0x801171CD):
            for mapped in (0x20,0x80,0xA0):
                with self.subTest(outer=hex(outer),mapped=hex(mapped)):
                    m=self.machine(outer);m.put(0x800FE030,mapped)
                    n=self.baseline(m);n.put(0x800FE030,0x20)
                    before=dict(m.memory);run(n);run(m)
                    # Compare nativeCircle outputs while leaving actual global
                    # mapped input unchanged (no global-input mutation required).
                    n.put(0x800FE030,mapped)
                    self.assertEqual(m.r,n.r)
                    self.assertEqual(clean(m.memory),clean(n.memory))
                    self.assertEqual(m.r[2],0x5002)
                    self.assertEqual(m.r[3],0x20)
                    self.assertEqual(m.get(c.STATE+c.VALID),1)
                    self.assertEqual(m.get(c.STATE+c.KIND),c.PLAYER)
                    self.assertEqual(m.get(c.STATE+c.CAP_DEPTH),2)
                    self.assertEqual(m.get(c.STATE+c.PREFIX),m.get(c.STACK))
                    self.assertEqual(m.get(c.STATE+c.PREFIX+4),outer)
                    self.assertEqual(m.get(c.STATE+c.REQUEST_GEN),7)
                    self.assertEqual(m.get(c.STATE+c.USED),11)
                    self.assertEqual(m.get(0x800FE030),mapped)
                    self.assertFalse(m.load_hazards)
                    self.assertEqual((m.lo,m.hi),(n.lo,n.hi))
                    for address,size,value in m.writes:
                        self.assertTrue(c.STATE<=address<c.STATE_END or SP-c.FRAME<=address<SP)

    def test_no_input_normal_circle_cancel_priority_and_context_fallback(self):
        cases=['none','normal_circle','cancel','square_cancel','dpad','priority100','priority800',
               'triangle','special','stale','used','noedge','wrongip','wrongop','overlay',
               'depth0','depth1','depth17','top','outer']
        for case in cases:
            with self.subTest(case=case):
                m=self.machine()
                inputs={'none':0,'normal_circle':0x20,'cancel':0x40,'square_cancel':0xC0,
                        'priority100':0x180,'priority800':0x880,'triangle':0x10}
                if case in inputs:m.put(0x800FE030,inputs[case])
                if case in ('none','normal_circle'):m.put(c.STATE+c.EDGE_VALID,0)
                if case=='dpad':m.put(0x800FDE7C,0x1080)
                if case=='special':m.put(0x800FED60,4,1);m.put(0x800FDE7C,5)
                if case=='stale':m.put(c.STATE+c.EDGE,10)
                if case=='used':m.put(c.STATE+c.USED,11)
                if case=='noedge':m.put(c.STATE+c.EDGE_VALID,0)
                if case=='wrongip':m.put(c.IP,0x80117401)
                if case=='wrongop':m.put(c.OPCODE,0x20)
                if case=='overlay':m.put(c.OVERLAY,2)
                if case.startswith('depth'):m.put(c.DEPTH,int(case[5:]))
                if case=='top':m.put(c.STACK+8,0x80116F71)
                if case=='outer':m.put(c.STACK+4,0x801165B4)
                n=self.baseline(m);run(n);run(m)
                self.assertEqual(m.r,n.r)
                self.assertEqual(clean(m.memory),clean(n.memory))
                self.assertEqual(m.get(c.STATE+c.VALID),0)
                self.assertFalse(m.load_hazards)

    def vm_data(self,m):
        memory={0x80030000+i:v for i,v in enumerate(self.boot[2048:])}
        memory.update({0x80116370+i:v for i,v in enumerate(self.mp)})
        memory.update(m.memory);m.memory=memory

    def dispatch_guard(self,m,op,ip):
        m.put(c.OPCODE,op);m.put(c.IP,ip)
        m.pc=DISPATCH;m.next_pc=m.pc+4
        for _ in range(2000):
            if m.pc==DISPATCH+12:return
            m.step()
        raise AssertionError('dispatch guard budget')

    def test_actual_final08_operand_boundary_and_precalc_shortcall(self):
        for outer in (0x801165B3,0x801171CD):
            m=self.machine(outer);run(m);self.vm_data(m)
            m.put(c.OPCODE,8);m.put(c.IP,0x8011742C)
            m.pc=DISPATCH;m.next_pc=m.pc+4
            run_to(m,0x12,0x801172DC)
            self.assertEqual(m.get(c.STATE+c.VALID),1)
            self.assertEqual(m.get(c.STATE+c.STAGE),1)
            self.assertEqual(m.get(c.DEPTH),2)
            self.assertIn(0x800B72CC,m.executed)
            # Boundary setup skips preceding combat/UI work explicitly. Then
            # original05 computes the real target and pushes17334, not a fake
            # hand-constructed descendant return address.
            m.put(c.OPCODE,5);m.put(c.IP,0x80117332)
            m.pc=DISPATCH;m.next_pc=m.pc+4
            run_to(m,0x2A,0x80117C56)
            self.assertEqual(m.get(c.STACK+8),0x80117334)
            self.dispatch_guard(m,0x2A,0x80117C56)
            self.assertEqual(m.get(c.STATE+c.VALID),1)
            self.assertEqual(m.get(c.STATE+c.STAGE),1)
            self.assertFalse(m.load_hazards)

    def test_cancel_operand_outside_accept_range_invalidates(self):
        m=self.machine();run(m)
        self.dispatch_guard(m,0x0F,0x8011742D)
        self.assertEqual(m.get(c.STATE+c.VALID),0)
        self.assertEqual(m.get(c.STATE+c.STAGE),0)
        self.assertFalse(m.load_hazards)

    def test_second_press_same_raw_sample_cannot_rearm(self):
        m=self.machine();run(m)
        self.assertEqual(m.get(c.STATE+c.VALID),1)
        m.pc=self.asm.labels['player'];m.next_pc=m.pc+4
        n=self.baseline(m);run(n);run(m)
        self.assertEqual(m.r,n.r)
        self.assertEqual(clean(m.memory),clean(n.memory))
        self.assertEqual(m.get(c.STATE+c.VALID),0)
        self.assertFalse(m.load_hazards)

if __name__=='__main__':unittest.main()
