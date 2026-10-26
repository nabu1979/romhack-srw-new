# SPDX-License-Identifier: MIT
"""Actual70/93/08 control flow with synthetic owned scenario scripts.
No BIOS/UI/gameplay claim; unrelated prelude services are not skipped in product.
"""
import unittest
import test_skip_single_press as old
from native_mips import Machine, words
from verify_battle_guard import create, DISPATCH
from skip_single_press_v2 import *

@unittest.skipUnless(old.BOOT.is_file() and old.MAP.is_file(),'private originals unavailable')
class AnchorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.boot=old.BOOT.read_bytes();cls.mp=old.MAP.read_bytes()
        cls.core,cls.a=generate()
    def machine(self):
        m=create(self.boot[2048:],self.mp,0x70,0x80074031)
        m.code.update(words(self.core,ENTRY))
        for name,(address,pre) in HOOKS.items():
            self.assertEqual((m.code[address],m.code[address+4]),pre)
            m.code[address]=(2<<26)|((self.a.labels[name]>>2)&0x3ffffff);m.code[address+4]=0
        for address in range(STATE,STATE_END):m.memory[address]=0
        for off,val in [(GEN,7),(REQUEST_GEN,7),(VALID,1),(STAGE,3),(KIND,COUNTER),(CAP_DEPTH,2),(ANCHOR_DEPTH,3)]:m.put(STATE+off,val)
        for i in range(3):m.put(STATE+PREFIX+i*4,m.get(STACK+i*4))
        m.put(OVERLAY,1)
        root=0x80160000;m.put(0x8007253C,root);m.put(root+0x110,0)
        target=0x801E0400;m.put(0x80101754,target)
        # Child93 branches to its own stock08; actual return is74033.
        for i,v in enumerate(bytes.fromhex('93 02 00 08')):m.put(target+i,v,1)
        target2=0x801E0500;m.put(0x8010175C,target2);m.put(target2,8,1)
        return m
    def boundary(self,m,op,ip):
        for _ in range(6000):
            m.step()
            if m.pc==DISPATCH and m.get(OPCODE)==op and m.get(IP)==ip:return
        self.fail('boundary '+hex(m.pc))
    def test_actual_two_child_calls_unrelated93_and_returns_preserve(self):
        m=self.machine()
        self.boundary(m,0x93,0x801E0401)
        self.assertEqual(m.get(STACK+12),0x80074033)
        self.boundary(m,8,0x801E0404)
        self.assertEqual(m.get(STATE+VALID),1)
        self.boundary(m,0x70,0x80074034)
        self.assertEqual(m.get(DEPTH),3)
        self.boundary(m,8,0x801E0501)
        self.assertEqual(m.get(STACK+12),0x80074036)
        self.boundary(m,0x7F,0x80074037)
        self.assertEqual(m.get(STATE+VALID),1)
        # Isolate final guard after unmodelled intervening native services;
        # no claim this test executed7F/22/72/8B.
        m.put(IP,0x80074046);m.put(OPCODE,0x93);m.put(CONDITION,1)
        m.pc=HOOKS['branch'][0];m.next_pc=m.pc+4;m.r[31]=old.RETURN
        old.run(m)
        self.assertEqual(m.get(IP),0x80074048)
        self.assertEqual(m.get(STATE+VALID),0)
        m.put(IP,0x80074046);m.pc=HOOKS['branch'][0];m.next_pc=m.pc+4
        old.run(m)
        self.assertEqual(m.get(IP),0x80074049)
        self.assertFalse(m.load_hazards)
    def test_first70_selects_scenario_without_vm_child_call(self):
        m=self.machine();m.put(IP,0x8007402E)
        m.put(0x800FEC0F,0,1);m.put(0x8010174D,0,1)
        m.put(0x80101758,0x801E0000);m.put(0x801E002C,0x400)
        # Same-scenario cache path: no CD/decode substitution needed.
        self.boundary(m,0x70,0x80074031)
        self.assertEqual(m.get(0x80101754),0x801E0400)
        self.assertEqual(m.get(DEPTH),3)
        self.assertNotIn(0x800C61DC,m.executed)  # shared push/IP-transfer tail
        self.assertNotIn(0x80032A8C,m.executed)
        self.assertEqual(m.get(STATE+VALID),1)
        self.assertFalse(m.load_hazards)
    def test_counter_full_native_confirmation_return_keeps_prefix(self):
        import test_single_press_vm_path as vm
        original=vm.generate
        try:
            vm.generate=generate
            m,result=vm.check_confirmation_path(self.boot,self.mp)
        finally:vm.generate=original
        self.assertEqual(result['frames_returned'],119)
        self.assertEqual(m.get(STATE+VALID),1)
        self.assertEqual(m.get(STATE+CAP_DEPTH),2)
        self.assertEqual(m.get(STATE+KIND),COUNTER)
        self.assertFalse(m.load_hazards)

    def test_depth1_counter_native_confirmation_call_and_guard(self):
        import test_single_press_vm_path as vm
        original_generate,original_create=vm.generate,vm.create
        def shallow(*args,**kwargs):
            m=original_create(*args,**kwargs)
            m.put(DEPTH,1);m.put(STACK,0x80116F71)
            return m
        try:
            vm.generate=generate;vm.create=shallow
            m,result=vm.check_confirmation_path(self.boot,self.mp)
        finally:vm.generate=original_generate;vm.create=original_create
        self.assertEqual(m.get(DEPTH),0)
        self.assertEqual(m.get(STATE+CAP_DEPTH),0)
        self.assertEqual(m.get(STATE+VALID),1)
        self.assertEqual(result['frames_returned'],119)
        # Isolate3C dispatch phase; actual combat calculations remain outside
        # this bounded test. Then execute actual native07 pushing first slot.
        m.put(IP,0x80116F97);m.put(OPCODE,0x3C)
        m.pc=DISPATCH;m.next_pc=m.pc+4;old.run(m,DISPATCH+12,3000)
        self.assertEqual(m.get(STATE+STAGE),2)
        m.put(IP,0x80116F98);m.put(OPCODE,7)
        m.pc=DISPATCH;m.next_pc=m.pc+4
        self.boundary(m,0x7F,0x8007402C)
        self.assertEqual(m.get(DEPTH),1)
        self.assertEqual(m.get(STACK),0x80116F99)
        self.assertEqual(m.get(STATE+ANCHOR_DEPTH),1)
        self.assertEqual(m.get(STATE+STAGE),3)
        m.put(IP,0x80074046);m.put(OPCODE,0x93);m.put(CONDITION,1)
        m.pc=HOOKS['branch'][0];m.next_pc=m.pc+4;m.r[31]=old.RETURN
        old.run(m)
        self.assertEqual(m.get(IP),0x80074048)
        self.assertEqual(m.get(STATE+VALID),0)
        self.assertFalse(m.load_hazards)
    def test_depth16_anchor_and_overflow_fail_closed(self):
        m=self.machine();m.put(DEPTH,15);m.put(STATE+CAP_DEPTH,15)
        m.put(0x801600FC,0x8007402B-0x801600FC)
        for i in range(15):
            m.put(STACK+i*4,0x80116500+i*4);m.put(STATE+PREFIX+i*4,0x80116500+i*4)
        m.put(STATE+STAGE,2);m.put(IP,0x80116F98);m.put(OPCODE,7)
        self.boundary(m,0x7F,0x8007402C)
        self.assertEqual(m.get(DEPTH),16);self.assertEqual(m.get(STATE+ANCHOR_DEPTH),16)
        old.run(m,DISPATCH+12,3000)
        self.assertEqual(m.get(STATE+VALID),1)
        m.put(DEPTH,17);m.pc=DISPATCH;m.next_pc=m.pc+4
        old.run(m,DISPATCH+12,3000)
        self.assertEqual(m.get(STATE+VALID),0)
        for bad in (16,0xFFFFFFFF):
            n=self.machine();n.put(STATE+CAP_DEPTH,bad);n.put(STATE+STAGE,1)
            old.run(n,DISPATCH+12,3000)
            self.assertEqual(n.get(STATE+VALID),0)

    def test_anchor_corruption_escape_generation_invalidate(self):
        for case in ('prefix','depth','childreturn','escape','generation'):
            with self.subTest(case=case):
                m=self.machine()
                if case=='prefix':m.put(STACK,0x80116666)
                if case=='depth':m.put(DEPTH,2)
                if case=='childreturn':
                    m.put(DEPTH,4);m.put(STACK+12,0x80074034)
                if case=='escape':m.put(IP,0x80118000)
                if case=='generation':m.put(STATE+GEN,8)
                old.run(m,DISPATCH+12,3000)
                self.assertEqual(m.get(STATE+VALID),0)
    def test_same_slot_reentry_does_not_resurrect_after_parent_escape(self):
        m=self.machine();m.put(IP,0x80116F9A);m.put(OPCODE,0x20);m.put(DEPTH,2)
        old.run(m,DISPATCH+12,3000)
        self.assertEqual(m.get(STATE+VALID),0)
        m.put(DEPTH,3);m.put(IP,0x80074046);m.put(OPCODE,0x93);m.put(CONDITION,1)
        m.pc=HOOKS['branch'][0];m.next_pc=m.pc+4;m.r[31]=old.RETURN
        old.run(m)
        self.assertEqual(m.get(IP),0x80074049)
    def test_deeper_3f_guard_never_consumes_parent_request(self):
        m=self.machine();m.put(DEPTH,4);m.put(STACK+12,0x80074033)
        m.put(IP,0x80074046);m.put(OPCODE,0x93);m.put(CONDITION,1)
        m.pc=HOOKS['branch'][0];m.next_pc=m.pc+4;m.r[31]=old.RETURN
        old.run(m)
        self.assertEqual(m.get(IP),0x80074049)
        self.assertEqual(m.get(STATE+VALID),1)
    def test_target93_full_native_abi_matches_only_operand_retarget(self):
        m=self.machine();m.put(IP,0x80074046);m.put(OPCODE,0x93);m.put(CONDITION,1)
        m.pc=HOOKS['branch'][0];m.next_pc=m.pc+4;m.r[31]=old.RETURN
        n=Machine(words(self.boot[2048:],0x80030000),m.pc,m.r)
        n.memory=dict(m.memory);n.put(0x80074046,2,2)
        sp=m.r[29];old.run(n);old.run(m);n.put(0x80074046,3,2)
        self.assertEqual(m.r,n.r)
        self.assertEqual((m.lo,m.hi),(n.lo,n.hi))
        self.assertEqual(old.clean(m.memory,sp),old.clean(n.memory,sp))
        self.assertFalse(m.load_hazards)

    def test_root_restore_always_invalidate_same_prefix(self):
        for name in ('root','restore'):
            m=self.machine();m.pc=HOOKS[name][0];m.next_pc=m.pc+4
            old.run(m,HOOKS[name][0]+8,3000)
            self.assertEqual(m.get(STATE+VALID),0)
            self.assertEqual(m.get(STATE+GEN),8)
    def test_wrong_kind_cannot_seal_counter_route(self):
        m=self.machine();m.put(STATE+KIND,PLAYER);m.put(STATE+STAGE,2)
        m.put(DEPTH,2);m.put(IP,0x80116F98);m.put(OPCODE,7)
        old.run(m,DISPATCH+12,3000)
        self.assertEqual(m.get(STATE+VALID),0)

    def known_prompt(self,kind,old_kind,stage,input_value,edge=False):
        m=self.machine();m.code.update(words(self.mp,0x80116370))
        m.put(STATE+KIND,old_kind);m.put(STATE+STAGE,stage)
        m.put(STATE+EPOCH,11);m.put(STATE+EDGE,11);m.put(STATE+USED,10);m.put(STATE+EDGE_VALID,int(edge))
        m.r[31]=old.RETURN
        if kind==COUNTER:
            m.put(DEPTH,4);m.put(STACK+12,0x80116F71)
            m.put(IP,0x801174D5);m.put(OPCODE,0x0E)
            m.put(0x80116180,0,1);m.put(0x80100D2C,0,1);m.put(0x800FDE18,0,1)
            m.r[3]=input_value;m.pc=HOOKS['poll'][0]
            m.put(m.r[29]+24,old.RETURN);m.put(m.r[29]+20,m.r[17]);m.put(m.r[29]+16,m.r[16])
        else:
            m.put(DEPTH,5);m.put(STACK+12,0x801165B3);m.put(STACK+16,0x801172DB)
            m.put(IP,0x801173FB);m.put(OPCODE,0x21)
            m.put(0x800FE030,input_value);m.put(0x800FDE7C,input_value);m.put(0x800FED60,0,1)
            m.pc=self.a.labels['player']
        m.next_pc=m.pc+4
        stop=0x800BF2BC if kind==COUNTER and input_value==0 else old.RETURN
        old.run(m,stop,5000)
        return m
    def test_new_known_prompt_normal_cancel_noedge_clears_old_intent(self):
        for kind in (COUNTER,PLAYER):
            for old_kind in (COUNTER,PLAYER):
                for stage in (1,3):
                    for value in (0x20,0x40,0):
                        with self.subTest(kind=kind,old_kind=old_kind,stage=stage,input=value):
                            m=self.known_prompt(kind,old_kind,stage,value)
                            self.assertEqual(m.get(STATE+VALID),0)
                            self.assertEqual(m.get(STATE+STAGE),0)
                            self.assertFalse(m.load_hazards)
    def test_new_known_square_replaces_old_owner_not_two_receipts(self):
        for kind in (COUNTER,PLAYER):
            m=self.known_prompt(kind,3-kind,3,0x80,edge=True)
            self.assertEqual(m.get(STATE+VALID),1)
            self.assertEqual(m.get(STATE+KIND),kind)
            self.assertEqual(m.get(STATE+STAGE),1)
            self.assertEqual(m.get(STATE+CAP_DEPTH),3 if kind==COUNTER else 4)
            self.assertEqual(m.get(STATE+USED),11)
            self.assertFalse(m.load_hazards)

    def test_unknown_story21_preserves_owner_without_retargeting(self):
        m=self.machine();m.code.update(words(self.mp,0x80116370))
        m.put(DEPTH,4);m.put(STACK+12,0x80074033)
        m.put(IP,0x801E0401);m.put(OPCODE,0x21)
        m.put(0x800FE030,0x80);m.put(0x800FDE7C,0x80);m.put(0x800FED60,0,1)
        m.put(STATE+EPOCH,11);m.put(STATE+EDGE,11);m.put(STATE+EDGE_VALID,1)
        m.pc=self.a.labels['player'];m.next_pc=m.pc+4;m.r[31]=old.RETURN
        old.run(m)
        self.assertEqual(m.r[2],0x5008)  # unmodified nativeSquare, notCircle
        self.assertEqual(m.get(STATE+VALID),1)
        self.assertEqual(m.get(STATE+KIND),COUNTER)
        self.assertEqual(m.get(STATE+STAGE),3)
        self.assertEqual(m.get(STATE+USED),0)
        self.assertFalse(m.load_hazards)

    def test_nested_story_poll_keeps_anchored_request(self):
        m=self.machine();m.put(DEPTH,4);m.put(STACK+12,0x80074033)
        m.put(IP,0x801E0401);m.put(OPCODE,0x0E)
        m.pc=HOOKS['poll'][0];m.next_pc=m.pc+4;m.r[3]=0x20
        m.put(m.r[29]+24,old.RETURN);m.put(m.r[29]+20,m.r[17]);m.put(m.r[29]+16,m.r[16])
        old.run(m)
        self.assertEqual(m.get(STATE+VALID),1)
        self.assertEqual(m.r[2],0x5000)
        self.assertFalse(m.load_hazards)

if __name__=='__main__':unittest.main()
