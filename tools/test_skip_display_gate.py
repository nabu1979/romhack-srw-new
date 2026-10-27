# SPDX-License-Identifier: MIT
"""Native VM/gate/controller with explicit display callback fixtures, not GPU."""
import unittest
from native_mips import words
from test_skip93_wait_contract import fixture,protected,FRAME,DISPATCH,RETURN
from test_combat_commit_native import BOOT,MAP
import skip_display_gate as g
import skip_single_press_v2 as r
import skip_presentation_controller as c
from mapped_prompt_receipt_bridge import BRIDGE_REQUEST_SEQ
BASE,CTRL,ENTRY,INTEGRITY,FRAMEVAR=0x80208000,0x80211100,0x80207000,0x8020f100,0x800FE024
CALLS=dict(zip(c.NAMES,range(0x8020f000,0x8020f050,16)))

@unittest.skipUnless(BOOT.is_file()and MAP.is_file(),'private originals unavailable')
class GateTests(unittest.TestCase):
    def setup_machine(self,caller=0x80117340,depth=3,scheduled=False):
        m=fixture(caller,depth);blob,_=g.generate(BASE,CTRL,ENTRY,INTEGRITY,FRAMEVAR,scheduled=scheduled,cleanup_states=(0x80213000,0x80213100,0x80213200,0x80213300) if scheduled else None);ctl,_=c.generate(ENTRY,CTRL,CALLS)
        m.code.update(words(blob,BASE));m.code.update(words(ctl,ENTRY))
        m.code[0x800C9FD0]=(2<<26)|((BASE>>2)&0x3ffffff);m.code[0x800C9FD4]=0
        for p in range(r.STATE,r.STATE_END):m.put(p,0,1)
        for p in range(CTRL,CTRL+32):m.put(p,0,1)
        m.put(g.OVERLAY,1)
        for off,v in((r.GEN,7),(r.REQUEST_GEN,7),(r.VALID,1),(r.STAGE,3),(r.CAP_DEPTH,depth-1),(r.ANCHOR_DEPTH,depth),(r.KIND,r.PLAYER if caller==0x80117340 else r.COUNTER),(BRIDGE_REQUEST_SEQ,1)):
            m.put(r.STATE+off,v)
        for i in range(depth):m.put(r.STATE+r.PREFIX+i*4,m.get(g.STACK+i*4))
        return m
    def frame(self,m,f,integrity=1,reject=False,stop_fallback=False):
        m.put(FRAMEVAR,f);m.pc=FRAME;m.next_pc=FRAME+4;m.r[31]=RETURN;calls=[]
        for _ in range(10000):
            if m.pc==RETURN:break
            if stop_fallback and m.pc==0x800C9FD8:break
            if m.pc==DISPATCH and m.get(g.IP)in(0x80117341,0x80116F9A):break
            if m.pc in CALLS.values() or m.pc==INTEGRITY:
                name='integrity' if m.pc==INTEGRITY else next(k for k,v in CALLS.items()if v==m.pc)
                calls.append(name);m.r[2]=integrity if name=='integrity' else (0 if reject and name=='admit' else 1)
                m.pc=m.r[31];m.next_pc=m.pc+4
            else:m.step()
        else:self.fail('frame budget')
        self.assertFalse(m.load_hazards);return calls
    def test_native_frame_epoch_increment_and_buffer_parity(self):
        m=self.setup_machine();m.put(0x800FE024,10);m.put(0x800FEC00,0,1)
        m.pc=0x80031C18;m.next_pc=m.pc+4
        for _ in range(30):
            if m.pc==0x80031C40:break
            m.step()
        else:self.fail('native frame epoch budget')
        self.assertEqual(m.get(0x800FE024),11);self.assertEqual(m.get(0x800FE334),1)
        self.assertFalse(m.load_hazards)
    def test_native_wait_then_display_controller_completion_original08(self):
        for caller in(0x80117340,0x80116F99):
            m=self.setup_machine(caller);before=protected(m)
            for f in range(5):
                self.frame(m,f);self.assertEqual(m.pc,RETURN);self.assertEqual(m.get(g.IP),0x80074046)
                self.assertEqual(protected(m),before)
            self.frame(m,5)
            self.assertEqual(m.get(g.IP),0x80117341 if caller==0x80117340 else 0x80116F9A)
            self.assertEqual(m.get(g.DEPTH),2);self.assertEqual(m.get(r.STATE+r.VALID),0)
            self.assertEqual(m.get(CTRL),c.CONSUMED)
            self.assertEqual(protected(m),before)
            self.assertEqual(m.executed.count(0x800B72CC),1)
            self.assertNotIn(0x80140374,m.executed);self.assertNotIn(0x80141FB4,m.executed)
    def test_pre_admission_invalid_or_clean_reject_native_fallback(self):
        for field,value in((r.VALID,0),(r.REQUEST_GEN,8),(r.CAP_DEPTH,0),(r.PREFIX,0),(BRIDGE_REQUEST_SEQ,0)):
            m=self.setup_machine();m.put(r.STATE+field,value)
            self.assertEqual(self.frame(m,0,stop_fallback=True),[]);self.assertEqual(m.pc,0x800C9FD8)
        m=self.setup_machine();self.assertEqual(self.frame(m,0,reject=True,stop_fallback=True),['admit'])
        self.assertEqual(m.pc,0x800C9FD8);self.assertEqual(m.get(r.STATE+r.VALID),0)
    def test_active_owner_or_integrity_loss_never_native_fallback_or_commit(self):
        for failure in('prefix','generation','condition','integrity'):
            m=self.setup_machine();self.frame(m,0);self.frame(m,1)
            if failure=='prefix':m.put(r.STATE+r.PREFIX,0)
            if failure=='generation':m.put(r.STATE+r.GEN,8)
            if failure=='condition':m.put(g.CONDITION,0)
            self.frame(m,2,integrity=0 if failure=='integrity' else 1)
            self.assertEqual(m.pc,RETURN);self.assertEqual(m.get(CTRL),c.FAULT)
            self.assertEqual(m.get(g.IP),0x80074046);self.assertNotIn(0x800C9FD8,m.executed)
            self.assertNotIn(0x80141FB4,m.executed)

if __name__=='__main__':unittest.main()
