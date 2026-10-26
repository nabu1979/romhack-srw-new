# SPDX-License-Identifier: MIT
"""Unintegrated mapped bridge native-VM tests; explicit UI stubs, no renderer."""
import unittest
from native_mips import words
import mapped_final_prompt_adapter as n
import mapped_prompt_receipt_bridge as b
import skip_single_press_v2 as o
import test_mapped_final_prompt_adapter as adapter_tests
from test_mapped_final_prompt_adapter import BASE,STATE,RETURN,run
from test_single_press_vm_path import STUBS
from verify_battle_guard import DISPATCH
FRAME=0x800B6E90

@unittest.skipUnless(__import__('test_player_decision_boundary').BOOT.is_file(),'private originals unavailable')
class BridgeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        adapter_tests.AdapterTests.setUpClass();cls.helper=adapter_tests.AdapterTests()
        cls.oldblob,cls.oldasm=o.generate()
        cls.blob,cls.asm=b.generate(0x80208000,STATE,o.STATE,cls.helper.asm.labels,cls.oldasm.labels)
    def machine(self,kind,depth=2):
        m=self.helper.machine(kind)
        m.put(n.DEPTH,depth)
        for i in range(depth):m.put(n.STACK+i*4,0x80116000+i*4)
        m.put(n.STACK+(depth-1)*4,0x801165B3 if kind==n.PLAYER else 0x80116F71)
        self.helper.sample(m,kind,0,0) # real adapter release-arm, original branch replay
        m.code.update(words(self.oldblob,o.ENTRY));m.code.update(words(self.blob,0x80208000))
        for addr in range(o.STATE,o.STATE_END):m.memory[addr]=0
        for name,(addr,pre)in n.HOOKS.items():
            m.code[addr]=(2<<26)|((self.helper.asm.labels[name]>>2)&0x3ffffff);m.code[addr+4]=0
        for name in('dispatch','root','restore'):
            addr=o.HOOKS[name][0];m.code[addr]=(2<<26)|((self.asm.labels[name]>>2)&0x3ffffff);m.code[addr+4]=0
        # No old raw/poll/early21/branch patches installed.
        for addr,(_,value)in STUBS.items():m.code[addr]=0x03E00008;m.code[addr+4]=0x34020000|value
        m.put(0x800FEBEC,0);m.put(0x800FE028,1,1);m.put(0x800FDCFC,0)
        return m
    def press(self,m,kind,key=0x80):
        m.put(n.IP,0x8011731D if kind==n.PLAYER else 0x801174D4)
        m.put(n.OPCODE,0x2A if kind==n.PLAYER else 0x0E)
        m.put(0x800FE030,key);m.put(0x800FDE7C,key)
        m.pc=FRAME;m.next_pc=m.pc+4;m.r[31]=RETURN
        # Execute original input handler and VM selection, then bridge nextdispatch.
        expected=(5,0x80117332)if kind==n.PLAYER else(0x0F,0x801174E2)
        for _ in range(8000):
            if m.pc==DISPATCH+8 and (m.get(n.OPCODE),m.get(n.IP)) not in ((0x2A,0x8011731D),(0x0E,0x801174D4)):break
            if m.pc==RETURN:break
            m.step()
        else:raise AssertionError('accept budget')
        return m
    def dispatch(self,m,op,ip):
        m.put(n.OPCODE,op);m.put(n.IP,ip);m.pc=DISPATCH;m.next_pc=m.pc+4
        run(m,DISPATCH+8)
    def test_actual_native_success_branch_transfers_once_then_seals(self):
        for kind in(n.PLAYER,n.COUNTER):
            for depth in(1,3):
                m=self.press(self.machine(kind,depth),kind)
                self.assertEqual(m.get(o.STATE+o.VALID),1)
                self.assertEqual(m.get(o.STATE+b.BRIDGE_REQUEST_SEQ),1)
                cap=depth if kind==n.PLAYER else depth-1
                self.assertEqual(m.get(o.STATE+o.CAP_DEPTH),cap)
                self.assertEqual(m.get(STATE+n.EVENT),0)
                # Bounded setup boundary fixture: substantive3C is NOT executed.
                # Counter confirmation return/preparation is tested separately.
                m.put(n.DEPTH,cap)
                self.dispatch(m,0x3C,0x8011733E if kind==n.PLAYER else 0x80116F97)
                self.assertEqual(m.get(o.STATE+o.STAGE),2)
                self.dispatch(m,7,0x8011733F if kind==n.PLAYER else 0x80116F98)
                self.assertEqual(m.get(o.STATE+o.STAGE),3)
                # Resume real07 after relocated dispatch to actual3F entry.
                for _ in range(2000):
                    if m.pc==DISPATCH and m.get(n.IP)==0x8007402C:break
                    m.step()
                else:self.fail('native07')
                self.assertEqual(m.get(n.DEPTH),cap+1)
                self.assertEqual(m.get(n.STACK+cap*4),0x80117340 if kind==n.PLAYER else 0x80116F99)
                self.assertFalse(m.load_hazards)
    def test_generation_prefix_and_unknown_success_point_rejected(self):
        for mutation in('generation','prefix','ip','kind','armed'):
            m=self.machine(n.PLAYER)
            # Explicit malformed-event fixtures, not purported real acceptance.
            m.put(STATE+n.EVENT,n.PLAYER);m.put(STATE+n.ARMED,0)
            if mutation=='generation':m.put(o.STATE+o.GEN,1)
            if mutation=='prefix':m.put(n.STACK,0x80116004)
            if mutation=='kind':m.put(STATE+n.KIND,n.COUNTER)
            if mutation=='armed':m.put(STATE+n.ARMED,1)
            self.dispatch(m,5,0x80117335 if mutation=='ip'else 0x80117332)
            self.assertEqual(m.get(o.STATE+o.VALID),0);self.assertEqual(m.get(STATE+n.EVENT),0)
            self.assertEqual(m.get(o.STATE+b.BRIDGE_REQUEST_SEQ),0)
    def test_native_counter_return_and_player_setup_child_anchor(self):
        m=self.press(self.machine(n.COUNTER,1),n.COUNTER);frames=0
        for _ in range(100000):
            if m.pc==RETURN:
                frames+=1;m.put(0x800FE030,0);m.put(0x800FDE7C,0)
                m.pc=FRAME;m.next_pc=FRAME+4;m.r[31]=RETURN
            if m.pc==DISPATCH and (m.get(n.OPCODE),m.get(n.IP))==(0x39,0x80116F8E):break
            m.step()
        else:self.fail('counter return budget')
        self.assertEqual(frames,119);self.assertEqual(m.get(o.STATE+o.VALID),1)
        self.assertEqual(m.get(n.DEPTH),0);self.assertFalse(m.load_hazards)
        m=self.press(self.machine(n.PLAYER),n.PLAYER)
        # Real accepted05 calls preparation script; stop before its substantive
        # unit/UI23/09 handler, whose BSS/resource fixture is not established.
        for _ in range(3000):
            if m.pc==DISPATCH+8 and m.get(n.DEPTH)==3:break
            m.step()
        else:self.fail('player child budget')
        self.assertEqual(m.get(n.STACK+8),0x80117334)
        self.assertEqual(m.get(o.STATE+o.VALID),1);self.assertFalse(m.load_hazards)

    def test_root_restore_and_same_slot_reuse_do_not_resurrect(self):
        for name in('root','restore'):
            m=self.press(self.machine(n.PLAYER),n.PLAYER)
            m.pc=self.asm.labels[name];m.next_pc=m.pc+4
            run(m,o.HOOKS[name][0]+8)
            self.assertEqual(m.get(STATE+n.GEN),1);self.assertEqual(m.get(o.STATE+o.GEN),1)
            self.assertEqual(m.get(o.STATE+o.VALID),0);self.assertEqual(m.get(STATE+n.EVENT),0)
            self.assertEqual(m.get(o.STATE+b.BRIDGE_REQUEST_SEQ),1)
            self.assertFalse(m.load_hazards)
        m=self.press(self.machine(n.PLAYER),n.PLAYER)
        self.dispatch(m,0x11,0x80116001)
        self.assertEqual(m.get(o.STATE+o.VALID),0)
        self.dispatch(m,5,0x80117332) # identical prefix/address, but no fresh event
        self.assertEqual(m.get(o.STATE+o.VALID),0)
        self.assertEqual(m.get(o.STATE+b.BRIDGE_REQUEST_SEQ),1)

    def test_serial_second_intent_and_wrap_rejection(self):
        m=self.press(self.machine(n.PLAYER),n.PLAYER)
        self.assertEqual(m.get(o.STATE+b.BRIDGE_REQUEST_SEQ),1)
        # New owned prompt: fresh actual release then press, same VM root.
        self.helper.sample(m,n.PLAYER,0,0)
        self.press(m,n.PLAYER)
        self.assertEqual(m.get(o.STATE+b.BRIDGE_REQUEST_SEQ),2)
        self.helper.sample(m,n.PLAYER,0,0)
        m.put(o.STATE+b.BRIDGE_REQUEST_SEQ,0xFFFFFFFF)
        self.press(m,n.PLAYER)
        self.assertEqual(m.get(o.STATE+b.BRIDGE_REQUEST_SEQ),0xFFFFFFFF)
        self.assertEqual(m.get(o.STATE+o.VALID),0)
        self.assertEqual(m.get(STATE+n.EVENT),0)

    def test_new_prompt_clears_old_and_normal_circle_cancel_do_not_transfer(self):
        for kind in(n.PLAYER,n.COUNTER):
            for key in(0x20,0x40):
                m=self.machine(kind);m.put(o.STATE+o.VALID,1);m.put(o.STATE+o.STAGE,1)
                self.press(m,kind,key)
                self.assertEqual(m.get(o.STATE+o.VALID),0);self.assertEqual(m.get(STATE+n.EVENT),0)
                self.assertFalse(m.load_hazards)

if __name__=='__main__':unittest.main()
