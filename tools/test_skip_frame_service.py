# SPDX-License-Identifier: MIT
"""Source-linked frame service/controller with explicit native fence/callback fixtures.
No real DrawSync, IRQ, GPU, VM progression or original result commit is simulated.
"""
import unittest
from native_mips import Machine,words
import skip_frame_service as f
import skip_presentation_controller as c
import skip_single_press_v2 as receipt
from mapped_prompt_receipt_bridge import BRIDGE_REQUEST_SEQ
B=0x8020D000;CTRL=0x80208000;STATE=0x80211100;SP=0x801FF000;STOP=0x81234560
OWNER=0x80300000;INTEGRITY=0x80300010
CALLBACKS=dict(zip(c.NAMES,range(0x80300100,0x80300150,16)))

class CPU(Machine):
    def step(self):
        w=self.code[self.pc]
        if w>>26==0 and w&63 in(17,19):
            # Standard MIPS-I MTHI/MTLO; preserve the base model's delay handling.
            pc=self.pc;value=self.r[(w>>21)&31];fn=w&63
            self.code[pc]=0
            try:super().step()
            finally:self.code[pc]=w
            if fn==17:self.hi=value
            else:self.lo=value
            return
        super().step()

class Fixture:
    def __init__(self,phase=c.ACQUIRE):
        raw,self.asm=f.generate(B,STATE,OWNER,INTEGRITY,CTRL)
        cb,_=c.generate(CTRL,STATE,CALLBACKS)
        self.m=CPU({**words(raw,B),**words(cb,CTRL)},B)
        for p in range(STATE,STATE+32,4):self.m.put(p,0)
        for off,val in ((c.PHASE,phase),(c.GEN,7),(c.SEQ,3),(c.FRAME,9)):
            self.m.put(STATE+off,val)
        self.m.put(receipt.STATE+receipt.GEN,7)
        self.m.put(receipt.STATE+BRIDGE_REQUEST_SEQ,3)
        self.m.put(0x800FE024,10)
        self.calls=[];self.owner=1;self.integrity=1;self.results={};self.post=None
    def invoke(self,direct=False,a0=0,ra=None,fence_result=0):
        m=self.m;m.r=[0xA0000000+i*0x10203 for i in range(32)];m.r[0]=0
        m.r[4]=a0;m.r[29]=SP;m.r[31]=ra if ra is not None else(STOP if direct else f.RETURN)
        stop=m.r[31];m.pc=self.asm.labels['service' if direct else 'entry'];m.next_pc=m.pc+4
        m.hi=0x10203040;m.lo=0x50607080;m.writes=[];self.calls=[];self.post=None
        for _ in range(5000):
            if m.pc==stop:break
            if m.pc==f.DRAW_SYNC:
                self.calls.append(('drawsync',m.r[4]));return_pc=m.r[31]
                # Deliberately clobber all non-SP/RA registers, even normally
                # callee-saved ones, to prove transparent post-call restoration.
                for i in range(1,32):
                    if i not in(29,31):m.r[i]=0xB0000000+i*0x10011
                m.r[2]=fence_result&0xffffffff;m.hi=0x13579BDF;m.lo=0x2468ACE0
                self.post=(m.r[:],m.hi,m.lo)
                m.pc=return_pc;m.next_pc=m.pc+4
            elif m.pc in(OWNER,INTEGRITY) or m.pc in CALLBACKS.values():
                name='owner' if m.pc==OWNER else 'integrity' if m.pc==INTEGRITY else next(k for k,v in CALLBACKS.items()if v==m.pc)
                self.calls.append((name,tuple(m.r[4:8])))
                result=self.owner if name=='owner' else self.integrity if name=='integrity' else self.results.get(name,1)
                m.r[2]=result&0xffffffff;m.hi=0xDEADBEEF;m.lo=0xCAFEBABE
                m.pc=m.r[31];m.next_pc=m.pc+4
            else:m.step()
        else:raise AssertionError('instruction budget')
        assert not m.load_hazards,m.load_hazards
        assert m.r[29]==SP and m.r[31]==stop
        assert all(SP-256<=p<p+n<=SP or STATE<=p<p+n<=STATE+32 for p,n,v in m.writes)
        if not direct:
            post,hi,lo=self.post
            for i in range(32):
                if i not in(29,31):assert m.r[i]==post[i],(i,hex(m.r[i]),hex(post[i]))
            assert (m.hi,m.lo)==(hi,lo)
            assert sum(k=='drawsync'for k,_ in self.calls)==1
        return self.calls
    def owned_writes(self):return [(p,n,v)for p,n,v in self.m.writes if STATE<=p<STATE+32]

class FrameServiceTests(unittest.TestCase):
    def test_wrapper_native_once_preserves_post_native_registers_hi_lo_sp_return(self):
        x=Fixture();calls=x.invoke()
        self.assertEqual(calls[0],('drawsync',0))
        self.assertEqual([k for k,_ in calls],['drawsync','owner','integrity','acquire'])
        self.assertEqual(x.m.get(STATE+c.PHASE),c.START)
    def test_wrapper_only_exact_successful_main_fence_services(self):
        for kw in ({'a0':1},{'ra':STOP},{'fence_result':1},{'fence_result':-1}):
            x=Fixture();calls=x.invoke(**kw)
            self.assertEqual([k for k,_ in calls],['drawsync']);self.assertEqual(x.owned_writes(),[])
    def test_idle_fault_consumed_transparent_no_owned_writes(self):
        for phase in(c.IDLE,c.FAULT,c.CONSUMED):
            for direct in(False,True):
                x=Fixture(phase);x.m.put(STATE+c.RESULT,1 if phase==c.CONSUMED else 0)
                calls=x.invoke(direct=direct)
                self.assertEqual([k for k,_ in calls],[]if direct else['drawsync'])
                self.assertEqual(x.owned_writes(),[])
                self.assertEqual(x.m.get(STATE+c.RESULT),1 if phase==c.CONSUMED else 0)
    def test_owner_generation_sequence_integrity_loss_faults_without_lifecycle_calls(self):
        for reason in('owner','generation','sequence','integrity','active_result'):
            x=Fixture()
            if reason=='owner':x.owner=0
            elif reason=='generation':x.m.put(receipt.STATE+receipt.GEN,8)
            elif reason=='sequence':x.m.put(receipt.STATE+BRIDGE_REQUEST_SEQ,4)
            elif reason=='integrity':x.integrity=0
            else:x.m.put(STATE+c.RESULT,1)
            x.invoke(direct=True)
            self.assertEqual(x.m.get(STATE+c.PHASE),c.FAULT)
            self.assertFalse(any(k in CALLBACKS for k,_ in x.calls))
            self.assertEqual(x.owned_writes(),[(STATE+c.PHASE,4,c.FAULT)])
    def test_real_controller_once_per_frame_and_terminal_result_left_for_vm(self):
        x=Fixture()
        for frame,phase in [(10,c.START),(11,c.RUN),(12,c.RESTORE),(13,c.NORMAL_FRAME),(14,c.CONSUMED)]:
            x.m.put(0x800FE024,frame);x.invoke()
            self.assertEqual(x.m.get(STATE+c.PHASE),phase)
            x.invoke();self.assertEqual(x.owned_writes(),[])
            self.assertFalse(any(k in CALLBACKS for k,_ in x.calls))
        self.assertEqual(x.m.get(STATE+c.RESULT),1)
        x.m.put(0x800FE024,15);x.invoke()
        self.assertEqual(x.m.get(STATE+c.RESULT),1);self.assertEqual(x.owned_writes(),[])
    def test_clean_reject_is_terminal_unconsumed_and_active_failure_faults(self):
        for result,phase,terminal in [(-1,c.CONSUMED,0xffffffff),(-2,c.FAULT,0),(0,c.ACQUIRE,0)]:
            x=Fixture();x.results['acquire']=result;x.invoke(direct=True)
            self.assertEqual(x.m.get(STATE+c.PHASE),phase)
            self.assertEqual(x.m.get(STATE+c.RESULT),terminal)
            x.invoke(direct=True);self.assertEqual(x.owned_writes(),[])

if __name__=='__main__':unittest.main()
