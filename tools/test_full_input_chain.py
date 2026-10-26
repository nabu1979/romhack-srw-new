# SPDX-License-Identifier: MIT
"""Linked final-input -> receipt -> gate. UI/combat boundary fixtures, not gameplay.

Native final input/selection, bridge, old stage transitions, native07 and gate
execute. VM setup/combat/prelude intervals are boundary fixtures, never a claim
that their handlers executed. MAP hook installation emulates verified postdecode
publication; decoder/readiness itself is covered by separate postdecode tests.
Stops at the real master admission entry, before its execution; no display
callback or GPU success is fabricated.
"""
import unittest
from native_mips import words
import test_mapped_final_prompt_adapter as adapter_test
from test_mapped_final_prompt_adapter import RETURN,run
import test_mapped_prompt_receipt_bridge as bridge_test
from test_mapped_prompt_receipt_bridge import FRAME,DISPATCH
from test_single_press_vm_path import STUBS,BOOT,MAP
import mapped_final_prompt_adapter as n
import skip_single_press_v2 as o
import skip_full_resident as full
import skip_component_layout as layout
import map_postdecode_hook as post
from mapped_prompt_receipt_bridge import BRIDGE_REQUEST_SEQ

@unittest.skipUnless(BOOT.is_file() and MAP.is_file(),'Private originals unavailable')
class InputChainTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        adapter_test.AdapterTests.setUpClass();cls.helper=adapter_test.AdapterTests()
        original=BOOT.read_bytes();target=bytearray(original);target[0x22f0]=8
        cls.core,cls.contract,cls.manifest=full.contract(original,bytes(target),MAP.read_bytes())
        cls.comp=cls.manifest['components']
    def machine(self,kind,outer=0x801165B3,release=True,ready=True):
        m=self.helper.machine(kind);m.code.update(words(self.core,layout.CODE))
        m.memory.update({layout.CODE+i:v for i,v in enumerate(self.core)})
        m.r[29]=0x801ff000;m.r[31]=RETURN;m.pc=self.manifest['init_entry'];m.next_pc=m.pc+4
        run(m,RETURN,250000)
        for p,pre,new in self.contract['patches']:
            self.assertEqual(m.code[p],pre);m.code[p]=new
        self.assertEqual((m.code[post.PATCH],m.code[post.PATCH+4]),post.PAIR)
        m.code[post.PATCH]=0x08000000|((self.comp['mapped_adapter']['labels']['player']>>2)&0x3ffffff);m.code[post.PATCH+4]=0
        m.put(layout.ADDR['postdecode']+post.READY,int(ready)) # explicit postdecode success/failure fixture
        m.put(n.STACK,outer if kind==n.COUNTER else 0x80116000)
        m.put(n.STACK+4,outer if kind==n.PLAYER else 0x80116f71)
        for p,(_,v)in STUBS.items():m.code[p]=0x03e00008;m.code[p+4]=0x34020000|v
        m.put(0x800FEBEC,0);m.put(0x800FE028,1,1);m.put(0x800FDCFC,0)
        if release:
            # Exact native patched hook entry, existing released-prompt input fixture.
            m.put(n.IP,0x8011731f if kind==n.PLAYER else 0x801174d5);m.put(n.OPCODE,0x2a if kind==n.PLAYER else 0x0e)
            m.put(0x800FDE7C,0);m.put(0x800FE030,0);m.r[4 if kind==n.PLAYER else 3]=0;m.r[2]=1;m.r[6]=1
            for off,r in((24,31),(20,17),(16,16)):m.put(m.r[29]+off,m.r[r])
            m.pc=n.HOOKS['player'if kind==n.PLAYER else'counter'][0];m.next_pc=m.pc+4
            run(m,RETURN if kind==n.PLAYER else 0x800bf2bc)
        return m
    def press(self,m,kind,key=0x80):return bridge_test.BridgeTests.press(self,m,kind,key)
    def dispatch(self,m,op,ip):return bridge_test.BridgeTests.dispatch(self,m,op,ip)
    def gate(self,m,kind):
        cap=2 if kind==n.PLAYER else 1
        # Explicit setup/prelude boundary fixture. No receipt metadata mutation.
        m.put(n.DEPTH,cap)
        self.dispatch(m,0x3c,0x8011733e if kind==n.PLAYER else 0x80116f97)
        self.assertEqual(m.get(o.STATE+o.STAGE),2)
        self.dispatch(m,7,0x8011733f if kind==n.PLAYER else 0x80116f98)
        for _ in range(3000):
            if m.pc==DISPATCH and m.get(n.IP)==0x8007402c:break
            m.step()
        else:self.fail('native07 budget')
        # Advance VM boundary over separately modelled prelude; no result/GPU claim.
        m.put(n.IP,0x80074046);m.put(n.OPCODE,0x93);m.put(o.CONDITION,1);m.put(0x800FE024,1)
        m.pc=DISPATCH;m.next_pc=m.pc+4;m.r[31]=RETURN
        for _ in range(10000):
            if m.pc==self.comp['presentation_master']['labels']['admit']:return True
            if m.pc in(0x800c9fd8,RETURN):return False
            m.step()
        self.fail('gate budget')
    def test_three_native_final_contexts_admit_without_injected_receipt(self):
        for kind,outer in((n.PLAYER,0x801165b3),(n.PLAYER,0x801171cd),(n.COUNTER,0x801165b3)):
            m=self.press(self.machine(kind,outer),kind)
            self.assertEqual(m.get(o.STATE+o.VALID),1);self.assertEqual(m.get(o.STATE+BRIDGE_REQUEST_SEQ),1)
            self.assertTrue(self.gate(m,kind));self.assertFalse(m.load_hazards)
    def test_circle_cancel_no_release_and_not_ready_never_issue_receipt(self):
        for kind in(n.PLAYER,n.COUNTER):
            for key,release,ready in((0x20,True,True),(0x40,True,True),(0x80,False,True),(0x80,True,False)):
                m=self.press(self.machine(kind,release=release,ready=ready),kind,key)
                self.assertEqual(m.get(o.STATE+o.VALID),0);self.assertEqual(m.get(o.STATE+BRIDGE_REQUEST_SEQ),0)
                self.assertFalse(m.load_hazards)
    def test_lifetime_root_restore_and_escape_clear_real_receipt(self):
        for name in('root','restore','escape'):
            m=self.press(self.machine(n.PLAYER),n.PLAYER);self.assertEqual(m.get(o.STATE+o.VALID),1)
            if name=='escape':self.dispatch(m,0x11,0x80116001)
            else:
                m.pc=o.HOOKS[name][0];m.next_pc=m.pc+4;run(m,o.HOOKS[name][0]+8)
            self.assertEqual(m.get(o.STATE+o.VALID),0)
            self.assertFalse(self.gate_after_invalidation(m));self.assertFalse(m.load_hazards)
    def gate_after_invalidation(self,m):
        m.put(n.IP,0x80074046);m.put(n.OPCODE,0x93);m.put(o.CONDITION,1);m.put(0x800FE024,1)
        m.pc=0x800c9fd0;m.next_pc=m.pc+4
        run(m,0x800c9fd8);return False
if __name__=='__main__':unittest.main()
