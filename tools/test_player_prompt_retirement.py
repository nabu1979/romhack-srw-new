# SPDX-License-Identifier: MIT
"""Prompt retirement only: generated CPU code and original hide semantics.
Component callbacks are explicit result fixtures, not real display/GPU proof.
"""
import unittest
from native_mips import Machine,words
import skip_presentation_master as p
import test_skip_presentation_master as base_tests
from test_skip_presentation_master import B,STOP,SP,E,KW

class PlayerPromptRetirementTests(unittest.TestCase):
    def fixture(self,kind=None,head=0x008B0005,callback=0x800DAB20):
        helper=base_tests.MasterTests();m=helper.fixture();self.live=helper.live
        raw,self.asm=p.generate(B,E,retire_player_prompt=True,**KW);m.code=words(raw,B)
        m.put(p.receipt.STATE+p.receipt.KIND,p.receipt.PLAYER if kind is None else kind)
        m.put(p.PROMPT_CALLBACK,callback)
        for i in range(4):
            for off in range(0x11E4):m.put(p.PROMPT_RECORD+i*0x11E4+off,(i*17+off)&255,1)
            m.put(p.PROMPT_RECORD+i*0x11E4,head if i==0 else 0xABCD0001+i*2)
        # Promptrecord arrays overlap other original globals; reset explicit
        # callback and VM-kind fields after synthetic array fill.
        m.put(p.PROMPT_CALLBACK,callback)
        m.put(p.PROMPT_RECORD+4,0x79C0008F);m.put(p.PROMPT_RECORD+8,0x0000010B)
        self.call(m,'admit');self.assertEqual(m.r[2],1)
        self.original={addr:m.get(addr,1) for addr in range(p.PROMPT_RECORD,p.PROMPT_RECORD+4*0x11E4)}
        self.original_callback=m.get(p.PROMPT_CALLBACK)
        return m
    def call(self,m,name,results=None):
        results=results or {};r=[0x12340000+i for i in range(32)];r[0]=0;r[4:7]=[7,1,10];r[29]=SP;r[31]=STOP
        m.r=r[:];m.pc=self.asm.labels[name];m.next_pc=m.pc+4;m.writes=[];calls=[]
        for _ in range(18000):
            if m.pc==STOP:break
            if m.pc in E.values():
                key=next(k for k,v in E.items()if v==m.pc);calls.append(key)
                if key in('snapshot','refresh'):
                    for i,v in enumerate(self.live):m.put(KW[key]+4*i,v)
                m.r[2]=results.get(key,1)&0xffffffff;m.pc=m.r[31];m.next_pc=m.pc+4
            else:m.step()
        else:self.fail('master budget')
        self.assertEqual(m.r[16:32],r[16:32]);self.assertFalse(m.load_hazards)
        self.assertTrue(all(0x80210000<=addr<addr+n<=0x80213000 or SP-64<=addr<addr+n<=SP or (addr,n)==(p.PROMPT_RECORD,4) for addr,n,v in m.writes))
        return m.r[2],calls
    def prompt_unchanged_except_head(self,m,head):
        self.assertEqual(m.get(p.PROMPT_RECORD),head)
        self.assertEqual(m.get(p.PROMPT_CALLBACK),self.original_callback)
        self.assertTrue(all(m.get(addr,1)==v for addr,v in self.original.items() if not p.PROMPT_RECORD<=addr<p.PROMPT_RECORD+4))
    def test_player_hide_word_only_then_one_future_frame_start_once(self):
        m=self.fixture();before={addr:m.get(addr,1) for addr in range(p.UNIT_BASE+324,p.UNIT_BASE+972)}
        self.assertEqual(self.call(m,'start'),(0,[]));self.prompt_unchanged_except_head(m,0x008B0004)
        self.assertIn((p.PROMPT_RECORD,4,0x008B0004),m.writes)
        self.assertEqual(m.get(KW['state']+p.PROMPT_RETIRE),1)
        self.assertEqual(self.call(m,'start'),(0,[]))
        m.put(0x800FE024,11);self.assertEqual(self.call(m,'start'),(1,['sequence_start']))
        self.assertEqual(m.get(KW['state']+p.PROMPT_RETIRE),2)
        self.assertEqual(self.call(m,'start'),(0xFFFFFFFE,[]))
        self.assertTrue(all(m.get(addr,1)==v for addr,v in before.items()))
    def test_counter_inactive_absent_callback_leave_all_prompts_untouched(self):
        for kw in({'kind':p.receipt.COUNTER},{'head':0x008B0004},{'callback':0}):
            m=self.fixture(**kw);head=m.get(p.PROMPT_RECORD)
            self.assertEqual(self.call(m,'start'),(1,['sequence_start']))
            self.prompt_unchanged_except_head(m,head)
            self.assertEqual(m.get(KW['state']+p.PROMPT_RETIRE),0)
    def test_unknown_active_profile_rejects_without_hiding(self):
        for kw in({'head':0x009B0005},{'head':0xFFFFFFFF},{'callback':0x800DAB24}):
            m=self.fixture(**kw);head=m.get(p.PROMPT_RECORD)
            self.assertEqual(self.call(m,'start'),(0xFFFFFFFE,[]));self.prompt_unchanged_except_head(m,head)
    def test_pending_future_epoch_and_reactivated_or_owner_drift_reject(self):
        for addr,val in ((0x800FE024,9),(p.PROMPT_RECORD,0x008B0005),(p.PROMPT_CALLBACK,0),(p.receipt.STATE+p.receipt.KIND,p.receipt.COUNTER)):
            m=self.fixture();self.call(m,'start');m.put(addr,val)
            self.assertEqual(self.call(m,'start'),(0xFFFFFFFE,[]))
        for addr,val in ((p.PROMPT_RECORD,0x008B0005),(p.PROMPT_CALLBACK,0),(p.receipt.STATE+p.receipt.KIND,p.receipt.COUNTER)):
            m=self.fixture();self.call(m,'start');m.put(addr,val)
            self.assertEqual(self.call(m,'integrity'),(0,[]))
    def test_each_owner_profile_word_drift_before_and_after_hide(self):
        for off,val in ((0,0x009B0005),(4,0x79C1008F),(8,0x10A)):
            m=self.fixture();m.put(p.PROMPT_RECORD+off,val)
            self.assertEqual(self.call(m,'start'),(0xFFFFFFFE,[]))
            self.assertEqual(m.get(KW['state']+p.PROMPT_RETIRE),0)
        for off,val in ((0,0x009B0004),(4,0x79C1008F),(8,0x10A)):
            m=self.fixture();self.assertEqual(self.call(m,'start'),(0,[]));m.put(p.PROMPT_RECORD+off,val)
            self.assertEqual(self.call(m,'integrity'),(0,[]))
            m.put(0x800FE024,11);self.assertEqual(self.call(m,'start'),(0xFFFFFFFE,[]))
    def test_next_admission_resets_retirement_state(self):
        m=self.fixture();self.call(m,'start');m.put(0x800FE024,11);self.call(m,'start')
        self.assertEqual(self.call(m,'admit')[0],1)
        self.assertEqual(m.get(KW['state']+p.PROMPT_RETIRE),0);self.assertEqual(m.get(KW['state']+p.PROMPT_FRAME),0)
        m.put(p.PROMPT_RECORD,0x008B0005);self.assertEqual(self.call(m,'start'),(0,[]))
    def test_original_native_hide_matches_generated_word_result(self):
        from test_combat_commit_native import BOOT,MAP
        if not(BOOT.is_file()and MAP.is_file()):self.skipTest('private originals unavailable')
        boot=BOOT.read_bytes();mp=MAP.read_bytes();native=Machine(words(boot[2048:],0x80030000),0x800BF0AC)
        for i,v in enumerate(mp[0x801177A8-0x80116370:0x801177AB-0x80116370]):native.put(0x801177A8+i,v,1)
        native.put(0x800FDC48,0x801177A8);native.put(p.PROMPT_RECORD,0x008B0005);native.r[31]=STOP;native.writes=[]
        for _ in range(100):
            if native.pc==STOP:break
            native.step()
        else:self.fail('native hide budget')
        m=self.fixture();self.call(m,'start')
        self.assertEqual(native.writes,[(p.PROMPT_RECORD,4,m.get(p.PROMPT_RECORD))])
        self.assertEqual(native.r[2],0x6003);self.assertEqual(native.get(0x800FDC48),0x801177A8)
        self.assertFalse(native.load_hazards)

if __name__=='__main__':unittest.main()
