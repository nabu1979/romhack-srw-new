# SPDX-License-Identifier: MIT
"""Native state machine with explicit callback-result fixtures, NOT rendering."""
import unittest
from native_mips import Machine,words
import skip_presentation_controller as p
BASE,STATE,STOP=0x80207000,0x80212000,0x81234560
CALLS=dict(zip(p.NAMES,range(0x8020e000,0x8020e050,16)))

class ControllerTests(unittest.TestCase):
    def machine(self):
        blob,_=p.generate(BASE,STATE,CALLS);m=Machine(words(blob,BASE),BASE)
        for a in range(STATE,STATE+32):m.put(a,0,1)
        return m
    def call(self,m,frame,seq=1,gen=7,results=None):
        results=results or {};before=[0x12340000+i for i in range(32)];before[0]=0
        before[4:7]=[gen,seq,frame];before[29]=0x801ff000;before[31]=STOP
        m.r=list(before);m.pc=BASE;m.next_pc=BASE+4;calls=[];writes=len(m.writes)
        for _ in range(3000):
            if m.pc==STOP:break
            if m.pc in CALLS.values():
                name=next(n for n,a in CALLS.items()if a==m.pc);calls.append(name)
                self.assertEqual(m.r[4:8],[gen,seq,frame,STATE])
                # This fixture does not mutate any renderer/GPU/game state.
                m.r[2]=results.get(name,1)&0xffffffff;m.pc=m.r[31];m.next_pc=m.pc+4
            else:m.step()
        else:self.fail('controller budget')
        self.assertFalse(m.load_hazards)
        self.assertTrue(all(m.r[i]==before[i]for i in list(range(16,24))+[28,29,30,31]))
        self.assertTrue(all(STATE<=a<STATE+32 or 0x801fefe0<=a<0x801ff000 for a,n,v in m.writes[writes:]))
        return m.r[2],calls
    def test_full_order_normal_frame_and_once_only(self):
        m=self.machine()
        expected=['admit','acquire','start','step','restore']
        for f,n in enumerate(expected):
            self.assertEqual(self.call(m,f),(0,[n]))
            self.assertEqual(self.call(m,f),(0,[]))
        self.assertEqual(m.get(STATE+p.PHASE),p.NORMAL_FRAME)
        self.assertEqual(self.call(m,5),(1,[]))
        self.assertEqual(self.call(m,6),(0xfffffffe,[]))
        self.assertEqual(self.call(m,7,seq=2),(0xfffffffe,[])) # terminal owner still pending
        m.put(STATE+p.RESULT,0) # explicit VM acknowledgement, not controller completion
        self.assertEqual(self.call(m,8,seq=2),(0,['admit']))
    def test_pre_admission_and_clean_rollback_reject(self):
        m=self.machine();self.assertEqual(self.call(m,0,results={'admit':0}),(0xffffffff,['admit']))
        self.assertEqual(m.get(STATE+p.PHASE),p.IDLE)
        self.call(m,1);self.assertEqual(self.call(m,2,results={'acquire':-1}),(0xffffffff,['acquire']))
        self.assertEqual(m.get(STATE+p.PHASE),p.CONSUMED)
    def test_pending_never_advances(self):
        m=self.machine();self.call(m,0)
        for f in range(1,5):
            self.assertEqual(self.call(m,f,results={'acquire':0}),(0,['acquire']))
            self.assertEqual(m.get(STATE+p.PHASE),p.ACQUIRE)
    def test_active_fault_does_not_fake_restore_or_commit(self):
        for bad in ('acquire','start','step','restore'):
            m=self.machine()
            for f,n in enumerate(p.NAMES):
                result=self.call(m,f,results={bad:-2})
                if n==bad:break
            self.assertEqual(result,(0,[bad]));self.assertEqual(m.get(STATE),p.FAULT)
            self.assertEqual(self.call(m,100),(0,[]))
    def test_wrong_owner_never_overwrites_lease(self):
        m=self.machine();self.call(m,0)
        before=bytes(m.get(STATE+i,1)for i in range(32))
        for g,s in ((8,1),(7,2)):
            self.assertEqual(self.call(m,10,gen=g,seq=s),(0xfffffffe,[]))
            self.assertEqual(bytes(m.get(STATE+i,1)for i in range(32)),before)
if __name__=='__main__':unittest.main()
