# SPDX-License-Identifier: MIT
"""Real scheduled gate/controller; callback outcomes are explicit fixtures."""
import unittest
from native_mips import words
from test_skip_display_gate import GateTests,BASE,CTRL,ENTRY,INTEGRITY,FRAMEVAR,CALLS,RETURN
import skip_display_gate as g
import skip_presentation_controller as c
import skip_frame_service as fs
import skip_single_press_v2 as r
from mapped_prompt_receipt_bridge import BRIDGE_REQUEST_SEQ
SERVICE=0x80209000
CLEAN=(0x80213000,0x80213100,0x80213200,0x80213300)
class ScheduledTests(unittest.TestCase):
    def fixture(self):
        self.helper=GateTests();m=self.helper.setup_machine(scheduled=True)
        _,a=g.generate(BASE,CTRL,ENTRY,INTEGRITY,FRAMEVAR,scheduled=True,cleanup_states=CLEAN)
        blob,self.s=fs.generate(SERVICE,CTRL,a.labels['owner_check'],INTEGRITY,ENTRY)
        m.code.update(words(blob,SERVICE));return m
    def vm(self,m,frame,**kw):return self.helper.frame(m,frame,**kw)
    def service(self,m,frame,integrity=1,acquire=1):
        m.put(FRAMEVAR,frame);m.pc=self.s.labels['service'];m.next_pc=m.pc+4;m.r[31]=RETURN;calls=[]
        for _ in range(10000):
            if m.pc==RETURN:break
            if m.pc==INTEGRITY or m.pc in CALLS.values():
                name='integrity'if m.pc==INTEGRITY else next(n for n,p in CALLS.items()if p==m.pc);calls.append(name)
                m.r[2]=(integrity if name=='integrity'else acquire if name=='acquire'else 1)&0xffffffff
                m.pc=m.r[31];m.next_pc=m.pc+4
            else:m.step()
        else:self.fail('budget')
        self.assertFalse(m.load_hazards);return calls
    def terminal(self,m,result=1):
        self.vm(m,0)
        if result==-1:
            self.service(m,1,acquire=-1)
            for p,v in zip(CLEAN,(12,0,0,0)):m.put(p,v)
            m.put(CLEAN[2]+4,0)
        else:
            for f in range(1,6):self.service(m,f)
            for p,v in zip(CLEAN,(10,4,0,0)):m.put(p,v)
            m.put(CLEAN[2]+4,0)
        self.assertEqual(m.get(CTRL),c.CONSUMED);self.assertEqual(m.get(CTRL+c.RESULT),result&0xffffffff)
    def test_vm_never_advances_active_controller(self):
        m=self.fixture();self.vm(m,0)
        for f in (1,2,3):
            self.assertEqual(self.vm(m,f),['integrity']);self.assertEqual(m.get(CTRL),c.ACQUIRE)
        self.assertIn('acquire',self.service(m,4));self.assertEqual(m.get(CTRL),c.START)
    def test_success_handoff_only_vm_advances_once(self):
        m=self.fixture();self.terminal(m)
        self.assertEqual(m.get(g.IP),0x80074046);self.assertEqual(m.get(r.STATE+r.VALID),1)
        self.service(m,6);self.assertEqual(m.get(CTRL+c.RESULT),1)
        self.vm(m,6);self.assertEqual(m.get(CTRL+c.RESULT),0);self.assertEqual(m.get(r.STATE+r.VALID),0)
        self.assertEqual(m.get(g.IP),0x80117341);self.assertEqual(m.executed.count(0x800B72CC),1)
    def test_pending_terminal_owner_loss_and_drift_freeze(self):
        for kind in('prefix','generation','sequence','integrity','badresult'):
            m=self.fixture();self.terminal(m)
            if kind=='prefix':m.put(r.STATE+r.PREFIX,0)
            if kind=='generation':m.put(r.STATE+r.GEN,8)
            if kind=='sequence':m.put(r.STATE+BRIDGE_REQUEST_SEQ,2)
            if kind=='badresult':m.put(CTRL+c.RESULT,2)
            self.vm(m,6,integrity=0 if kind=='integrity'else 1)
            self.assertEqual(m.get(CTRL),c.FAULT);self.assertEqual(m.get(g.IP),0x80074046)
            self.assertNotIn(0x800C9FD8,m.executed)
    def test_success_requires_retired_resources(self):
        for p in CLEAN+(CLEAN[2]+4,):
            m=self.fixture();self.terminal(m);m.put(p,99)
            self.vm(m,6);self.assertEqual(m.get(CTRL),c.FAULT)
            self.assertEqual(m.get(g.IP),0x80074046)
    def test_clean_reject_handoff_requires_retired_resources(self):
        m=self.fixture();self.terminal(m,-1);self.vm(m,2,stop_fallback=True)
        self.assertEqual(m.pc,0x800C9FD8);self.assertEqual(m.get(CTRL+c.RESULT),0)
        for p in CLEAN+(CLEAN[2]+4,):
            m=self.fixture();self.terminal(m,-1);m.put(p,99)
            self.vm(m,2,stop_fallback=True);self.assertEqual(m.get(CTRL),c.FAULT)
            self.assertNotIn(0x800C9FD8,m.executed)
if __name__=='__main__':unittest.main()
