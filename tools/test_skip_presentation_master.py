# SPDX-License-Identifier: MIT
"""Master ABI/ownership with explicit component-result fixtures, NOT E2E/GPU."""
import unittest
from native_mips import Machine,words
import skip_presentation_master as p
from skip_result_plan import MAGIC
B=0x8020C000;STOP=0x81234560;SP=0x801FF000
E=dict(zip(p.FIELDS,range(0x80300000,0x80300000+len(p.FIELDS)*16,16)))
KW=dict(state=0x80211B00,seal=0x80211C00,actors=0x80212400,snapshot=0x80212000,refresh=0x80212080,plan=0x80212100,lease_state=0x80211400,gpu_state=0x80211200,task_state=0x80211900,sequence_state=0x80211D00,ready=0x80211A04)

class MasterTests(unittest.TestCase):
    def fixture(self):
        b,a=p.generate(B,E,**KW);m=Machine(words(b,B),B)
        for addr in range(0x80210000,0x80213000):m.put(addr,0,1)
        self.asm=a;self.live=[MAGIC,1,1000,1200,1500,1500,1,2]+[0x40870,0,100]+[0]*17
        self.assertEqual(len(self.live),28)
        m.put(0x800851B0,0);m.put(0x800FE024,10);m.put(KW['ready'],1);m.put(p.receipt.STATE+p.receipt.GEN,7);m.put(p.receipt.STATE+p.BRIDGE_REQUEST_SEQ,1)
        for role in(1,2):
            for i in range(324):m.put(p.UNIT_BASE+role*324+i,(role*7+i)&255,1)
            for i in range(32):m.put(p.MAP_BASE+role*32+i,(role*3+i)&255,1)
        return m
    def call(self,m,name,results=None):
        results=results or {};r=[0x12340000+i for i in range(32)];r[0]=0;r[4:7]=[7,1,10];r[29]=SP;r[31]=STOP
        m.r=r[:];m.pc=self.asm.labels[name];m.next_pc=m.pc+4;calls=[];m.writes=[]
        for _ in range(15000):
            if m.pc==STOP:break
            if m.pc in E.values():
                k=next(k for k,v in E.items()if v==m.pc);calls.append(k)
                # Explicit ABI fixture: live snapshot/write outputs only.
                if k in('snapshot','refresh'):
                    dst=KW[k]
                    for i,v in enumerate(self.live):m.put(dst+4*i,v)
                m.r[2]=results.get(k,1)&0xffffffff;m.pc=m.r[31];m.next_pc=m.pc+4
            else:m.step()
        else:self.fail('budget')
        self.assertEqual(m.r[16:32],r[16:32]);self.assertFalse(m.load_hazards)
        self.assertTrue(all(0x80210000<=a<a+n<=0x80213000 or SP-64<=a<a+n<=SP for a,n,v in m.writes))
        return m.r[2],calls
    def test_admission_copies_actor_seal_and_integrity_detects_changes(self):
        m=self.fixture();result,calls=self.call(m,'admit');self.assertEqual(result,1)
        self.assertEqual(calls,['normal_admit','snapshot','plan','assets','miss','refresh','sequence_init'])
        self.assertEqual([m.get(KW['seal']+4*i)for i in range(8)],[1,1,8,1,2,1000,1200,p.UNIT_BASE])
        self.assertEqual(self.call(m,'integrity')[0],1)
        for address in (p.UNIT_BASE+324+100,p.MAP_BASE+64+12):
            old=m.get(address,1);m.put(address,old^1,1);self.assertEqual(self.call(m,'integrity')[0],0);m.put(address,old,1)
        self.live[10]=101;self.assertEqual(self.call(m,'integrity')[0],0)
    def test_not_ready_and_asset_failure_do_not_publish_or_call_transaction(self):
        m=self.fixture();m.put(KW['ready'],0);self.assertEqual(self.call(m,'admit'),(0,[]))
        m=self.fixture();v,calls=self.call(m,'admit',{'assets':0});self.assertEqual(v,0)
        self.assertEqual(m.get(KW['seal']),0);self.assertEqual(m.get(KW['state']+p.VALID),0)
        self.assertNotIn('transaction',calls);self.assertNotIn('sequence_init',calls)
    def test_callback_result_conversion_keeps_active_faults(self):
        m=self.fixture();self.call(m,'admit')
        for v in(-2,-1,0,1):self.assertEqual(self.call(m,'acquire',{'transaction':v})[0],v&0xffffffff)
        self.assertEqual(self.call(m,'start',{'sequence_start':0})[0],0xfffffffe)
        for v,want in((0,0xfffffffe),(1,0),(2,1)):
            self.assertEqual(self.call(m,'step',{'sequence_step':v})[0],want)
        for v,want in((-1,0xffffffff),(0,1),(1,0)):
            self.assertEqual(self.call(m,'fence',{'gpu':v})[0],want)
    def test_native_receipt_generation_and_sequence_seal_checked(self):
        for off in(p.receipt.GEN,p.BRIDGE_REQUEST_SEQ):
            m=self.fixture();self.call(m,'admit');addr=p.receipt.STATE+off;m.put(addr,m.get(addr)+1)
            self.assertEqual(self.call(m,'integrity'),(0,[]))
if __name__=='__main__':unittest.main()
