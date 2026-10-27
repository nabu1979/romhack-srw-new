# SPDX-License-Identifier: MIT
"""Native generated retirement barrier + original task runner, explicit GPU fence.
No real frame submission/GPU completion is claimed by the fence fixture.
"""
import unittest
from native_mips import Machine,words
from map_event_sequencer import generate,RETIRE_FRAME,STAGE,PHASE,SIZE
import test_map_event_sequencer as native_sequence
from test_map_event_sequencer import FENCE,BOOT,MAP,TOKEN,GENERATION,STOP,UNIT
FRAME=0x800FE024

class InitBarrierTests(unittest.TestCase):
    def test_init_clears_retirement_epoch_and_all_owned_state(self):
        blob,a,c=generate(0x805b0000,0x805b1000,FENCE,submission_barrier=True)
        m=Machine(words(blob,c['base']),a.labels['init']);m.r[31]=STOP
        for p in range(c['state'],c['state']+SIZE):m.put(p,0xa5,1)
        m.writes=[]
        for _ in range(200):
            if m.pc==STOP:break
            m.step()
        else:self.fail('init budget')
        self.assertEqual(m.r[2],1);self.assertEqual(m.get(c['state']+RETIRE_FRAME),0)
        self.assertEqual(bytes(m.get(c['state']+i,1)for i in range(SIZE)),bytes(SIZE))
        self.assertTrue(all(c['state']<=p<p+n<=c['state']+SIZE for p,n,v in m.writes))

@unittest.skipUnless(BOOT.is_file()and MAP.is_file(),'private exact originals unavailable')
class NativeBarrierTests(unittest.TestCase):
    def fixture(self,events):
        h=native_sequence.NativeSequenceTests();m,_,_,ta,tc=h.fixture(events)
        blob,a,c=generate(ta.labels['start'],ta.labels['poll'],FENCE,submission_barrier=True)
        m.code.update(words(blob,c['base']));m.put(FRAME,100)
        return h,m,a,c,ta
    def retired(self):
        h,m,a,c,ta=self.fixture([(2,1200,0,2)]);log=[];fences=[]
        self.assertEqual(h.call(m,a.labels['start'],ta,log,fences),1)
        for frame in range(100,300):
            m.put(FRAME,frame);m.pc=0x800e8e18;m.next_pc=m.pc+4
            h.execute(m,0x800e9150,ta.labels['start'],log,fences)
            self.assertEqual(h.call(m,a.labels['step'],ta,log,fences),1)
            if m.get(c['state']+STAGE)&1:break
        else:self.fail('native task did not retire')
        self.assertEqual(m.get(c['state']+RETIRE_FRAME),frame)
        self.assertEqual(fences,[]);self.assertEqual(len(log),1)
        return h,m,a,c,ta,log,fences,frame
    def test_same_retirement_epoch_never_fences_or_starts_next_task(self):
        h,m,a,c,ta,log,fences,frame=self.retired()
        for _ in range(3):
            self.assertEqual(h.call(m,a.labels['step'],ta,log,fences),1)
            self.assertEqual(m.get(c['state']+RETIRE_FRAME),frame)
            self.assertEqual(fences,[]);self.assertEqual(len(log),1)
        m.put(FRAME,frame+1);m.fence_script=[1,0]
        self.assertEqual(h.call(m,a.labels['step'],ta,log,fences),1)
        self.assertEqual(fences,[1]);self.assertEqual(len(log),1)
        self.assertEqual(h.call(m,a.labels['step'],ta,log,fences),1)
        self.assertEqual(fences,[1,0]);self.assertEqual(len(log),2)
        self.assertEqual(m.get(c['state']+STAGE),2)
        self.assertFalse(m.load_hazards)
    def test_future_retirement_epoch_faults_without_fence_or_next_task(self):
        h,m,a,c,ta,log,fences,frame=self.retired()
        m.put(FRAME,frame-1)
        self.assertEqual(h.call(m,a.labels['step'],ta,log,fences),0)
        self.assertEqual(m.get(c['state']+PHASE),3)
        self.assertEqual(fences,[]);self.assertEqual(len(log),1)
    def test_two_events_require_later_frame_after_each_native_retirement(self):
        h,m,a,c,ta=self.fixture([(2,1200,0,2),(1,1000,100,1)])
        log=[];fences=[];retirements=[]
        self.assertEqual(h.call(m,a.labels['start'],ta,log,fences),1)
        for frame in range(100,600):
            m.put(FRAME,frame);m.pc=0x800e8e18;m.next_pc=m.pc+4
            h.execute(m,0x800e9150,ta.labels['start'],log,fences)
            before_stage=m.get(c['state']+STAGE);before_log=len(log);before_fence=len(fences)
            result=h.call(m,a.labels['step'],ta,log,fences)
            if not before_stage&1 and m.get(c['state']+STAGE)&1:
                retirements.append(frame)
                self.assertEqual(m.get(c['state']+RETIRE_FRAME),frame)
                self.assertEqual((len(log),len(fences)),(before_log,before_fence))
                self.assertEqual(h.call(m,a.labels['step'],ta,log,fences),1)
                self.assertEqual((len(log),len(fences)),(before_log,before_fence))
            if result==2:break
            self.assertEqual(result,1)
        else:self.fail('sequence did not complete')
        self.assertEqual(len(retirements),4)
        self.assertEqual([v[1]for v in log],[3,2,0,1]);self.assertEqual(fences,[1,0]*4)
        self.assertEqual(m.get(c['state']+PHASE),2)
        self.assertEqual(m.get(UNIT+0x144),1000<<13);self.assertEqual(m.get(UNIT+2*0x144),1200<<13)
        self.assertFalse(m.load_hazards)

if __name__=='__main__':unittest.main()
