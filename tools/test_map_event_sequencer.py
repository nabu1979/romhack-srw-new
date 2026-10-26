# SPDX-License-Identifier: MIT
"""Actual task-driver/native-runner connection; GPU fence is an explicit fixture."""
import unittest
import hashlib
from native_mips import words
from map_event_sequencer import generate,PHASE,PLAN,SEAL
import test_map_task_driver as td
from test_map_task_driver import BOOT,MAP,TOKEN,STACK,STOP,IP
GENERATION=7;FENCE=0x80603f00;UNIT=0x80170000
REPORT=[]
class BuilderTests(unittest.TestCase):
    def test_layout_bounds(self):
        self.assertEqual(generate(0x805b0000,0x805b1000,FENCE)[0],generate(0x805b0000,0x805b1000,FENCE)[0])
        with self.assertRaises(ValueError):generate(0x805b0000,0x805b1000,FENCE,plan=0x80602000)


    def test_default_bytes_and_compact_integration_layout(self):
        blob,_,_=generate(0x805b0000,0x805b1000,FENCE)
        self.assertEqual(hashlib.sha256(blob).hexdigest(), 'f913e70b5b3245dd658745d13d6fab8382a32a6e429e77132089f7a9f3aff8ae')
        options=dict(base=0x80208000,state=0x80211d00,plan=0x80212100,seal=0x80211c00,end=0x80213000)
        compact,_,_=generate(0x80205000,0x80206000,0x80207000,**options)
        self.assertLess(options['base']+len(compact),0x80210000)
        for override in ({'seal':0x80208000}, {'plan':0x80208004}, {'state':0x80208008},
                         {'plan':0x80211d00}, {'seal':0x80212100}, {'end':0x80212104}):
            with self.subTest(override=override),self.assertRaises(ValueError):
                generate(0x80205000,0x80206000,0x80207000,**(options|override))

@unittest.skipUnless(BOOT.is_file() and MAP.is_file(),'private exact originals unavailable')
class NativeSequenceTests(unittest.TestCase):
    def fixture(self,events):
        m,ta,tsa,tc=td.NativeDriverTests().fixture()
        blob,a,c=generate(ta.labels['start'],ta.labels['poll'],FENCE)
        m.code.update(words(blob,c['base']))
        for addr in range(c['state'],c['state']+160):m.put(addr,0,1)
        for addr in range(c['plan'],c['plan']+40):m.put(addr,0,1)
        m.put(c['plan'],1);m.put(c['plan']+4,len(events))
        for i,event in enumerate(events):
            for j,value in enumerate(event):m.put(c['plan']+8+16*i+4*j,value)
        for i,value in enumerate((1,TOKEN,GENERATION,1,2,1000,1200,UNIT)):m.put(c['seal']+4*i,value)
        pal=0x805f1000;source0=0x805f2000;source1=0x805f3000
        for start,size in ((pal,1024),(source0,2048),(source1,2048),(0x800FEB38,96)):
            for i in range(size):m.put(start+i,0,1)
        for addr,value in ((0x801028B4,UNIT),(0x801160F8,source0),(0x801160FC,source1),(0x80116178,pal),(0x800851AC,11),(0x800851B0,source0)):
            m.put(addr,value)
        for i in range(3):m.put(0x80080DB0+i,0,1)
        m.put(0x801028B0,1,1)
        for unit,hp in ((1,1000),(2,1200)):
            m.put(0x80116187+unit,unit,1);m.put(UNIT+unit*0x144,hp<<13);m.put(UNIT+unit*0x144+4,1500)
            for addr,value in ((0x80100E47+unit*32,0),(0x80100E3C+unit*32,9),(0x80100E3D+unit*32,7)):m.put(addr,value,1)
        return m,a,c,ta,tc
    def execute(self,m,stop,task_start,log,fences):
        for _ in range(150000):
            if m.pc==stop:return
            if m.pc==task_start:log.append(tuple(m.r[4:8]))
            if m.pc==FENCE:
                self.assertEqual(m.r[4],1)
                fences.append(m.fence_script.pop(0) if getattr(m,'fence_script',[]) else (1 if len(fences)%2==0 else 0))
                m.r[2]=fences[-1];m.pc=m.r[31];m.next_pc=m.pc+4
            elif m.pc==0xa0:
                if m.r[9]==0x1b:
                    n=0
                    while m.get(m.r[4]+n,1):n+=1
                    m.r[2]=n
                elif m.r[9]==0x2b:
                    for i in range(m.r[6]):m.put(m.r[4]+i,m.r[5]&255,1)
                    m.r[2]=m.r[4]
                else:raise AssertionError('unsupported BIOS')
                m.pc=m.r[31];m.next_pc=m.pc+4
            else:m.step()
        raise AssertionError('instruction budget')
    def call(self,m,entry,ta,log,fences,token=TOKEN,generation=GENERATION):
        m.pc=entry;m.next_pc=entry+4;m.r[4]=token;m.r[5]=generation;m.r[31]=STOP
        regs=m.r[16:32];self.execute(m,STOP,ta.labels['start'],log,fences)
        self.assertEqual(m.r[16:32],regs);return m.r[2]
    def test_actual_sequence_all_classes_and_two_events(self):
        cases=[[(2,1200,250,1)],[(2,1200,0,1)],[(2,1200,0,2)],[(2,1200,1200,3)],
               [(2,1200,100,1),(1,1000,1000,3)],[(2,1200,0,2),(1,1000,0,1)]]
        for events in cases:
            m,a,c,ta,tc=self.fixture(events);log=[];fences=[]
            self.assertEqual(self.call(m,a.labels['start'],ta,log,fences),1)
            for frame in range(500):
                m.pc=0x800e8e18;m.next_pc=m.pc+4
                self.execute(m,0x800e9150,ta.labels['start'],log,fences)
                result=self.call(m,a.labels['step'],ta,log,fences)
                if result==2:break
                self.assertEqual(result,1,(events,frame,m.get(c['state'])))
            else:raise AssertionError('sequence never completed')
            expected=[]
            for recipient,before,damage,kind in events:
                expected.extend([(TOKEN,3 if kind==2 else 0,recipient,(-damage)&0xffffffff),
                                 (TOKEN,1 if damage else 2,recipient,(-damage)&0xffffffff)])
            self.assertEqual(log,expected);self.assertEqual(fences,[1,0]*len(expected))
            self.assertEqual(m.get(UNIT+0x144),1000<<13);self.assertEqual(m.get(UNIT+2*0x144),1200<<13)
            self.assertEqual(m.get(0x800fdc48),IP);self.assertEqual(m.get(c['state']+PHASE),2)
            prior=len(log);self.assertEqual(self.call(m,a.labels['start'],ta,log,fences),0);self.assertEqual(self.call(m,a.labels['step'],ta,log,fences),0);self.assertEqual(len(log),prior)
            self.assertFalse(m.load_hazards)
            REPORT.append({'events':events,'frames':frame+1,'task_start_kinds':[x[1]for x in log],'fence_fixture_returns':fences,'unit_HP_unchanged':True,'one_shot':True})
    def test_invalid_plan_seal_or_live_HP_never_starts(self):
        for case in ('count','recipient','before','damage','missdamage','earlykill','sealgen','livehp','unitbase','unknownkind','hitfulldamage'):
            events=[(2,1200,10,1)] if case!='earlykill' else [(2,1200,1200,3),(1,1000,0,1)]
            m,a,c,ta,tc=self.fixture(events);log=[];fences=[]
            edits={'count':(c['plan']+4,0),'recipient':(c['plan']+8,72),'before':(c['plan']+12,1199),
                   'damage':(c['plan']+16,1201),'unitbase':(c['seal']+28,0x805F4000),'unknownkind':(c['plan']+20,4),'hitfulldamage':(c['plan']+16,1200),'missdamage':(c['plan']+20,2),'sealgen':(c['seal']+8,8),'livehp':(UNIT+2*0x144,1199<<13)}
            if case in edits:m.put(*edits[case])
            self.assertEqual(self.call(m,a.labels['start'],ta,log,fences),0,case);self.assertEqual(log,[])
    def test_generation_loss_during_presentation_faults_without_new_task(self):
        m,a,c,ta,tc=self.fixture([(2,1200,0,2)]);log=[];fences=[]
        self.assertEqual(self.call(m,a.labels['start'],ta,log,fences),1)
        m.put(c['seal']+8,GENERATION+1)
        self.assertEqual(self.call(m,a.labels['step'],ta,log,fences),0)
        self.assertEqual(m.get(c['state']+PHASE),3);self.assertEqual(len(log),1)
    def test_negative_gpu_fixture_stops_without_next_stage(self):
        m,a,c,ta,tc=self.fixture([(2,1200,0,2)]);log=[];fences=[];m.fence_script=[0xffffffff]
        self.assertEqual(self.call(m,a.labels['start'],ta,log,fences),1)
        for _ in range(100):
            m.pc=0x800e8e18;m.next_pc=m.pc+4;self.execute(m,0x800e9150,ta.labels['start'],log,fences)
            result=self.call(m,a.labels['step'],ta,log,fences)
            if result==0:break
            self.assertEqual(result,1)
        else:raise AssertionError('negative fence not observed')
        self.assertEqual(len(log),1);self.assertEqual(m.get(c['state']+PHASE),3)
        self.assertEqual(m.get(UNIT+2*0x144),1200<<13)
if __name__=='__main__':unittest.main()
