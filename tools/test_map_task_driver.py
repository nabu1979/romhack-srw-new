# SPDX-License-Identifier: MIT
"""Original config/task-start ABI, not an integrated 93/GPU gameplay test."""
import unittest
from native_mips import Machine,words
from map_task_driver import generate,KINDS
from test_map_display_scripts import ArithmeticMachine
from test_map_display_components import BOOT,MAP,load_code
RUNNER_REPORT={}
STOP=0x81234560;IP=0x80117799;TOKEN=0x19791234;STACK=0x805E0000
class BuilderTests(unittest.TestCase):
    def test_layout_deterministic(self):
        self.assertEqual(generate()[0],generate()[0])
        for kw in ({'pool':0x805B0000},{'state':0x805B0001},{'base':0x80100000}):
            with self.assertRaises(ValueError):generate(**kw)

@unittest.skipUnless(BOOT.is_file() and MAP.is_file(),'private originals unavailable')
class NativeDriverTests(unittest.TestCase):
    def fixture(self):
        blob,a,script,sa,c=generate();code=load_code();code.update(words(blob,c['base']))
        r=[0x12340000+i for i in range(32)];r[0]=0;r[29]=STACK;r[31]=STOP
        m=ArithmeticMachine(code,c['base'],r)
        m.memory.update({0x80030000+i:v for i,v in enumerate(BOOT.read_bytes()[2048:])})
        for addr in range(c['pool'],c['pool']+24576):m.put(addr,0,1)
        for addr in range(c['state'],c['state']+32):m.put(addr,0,1)
        for addr in range(STACK-4096,STACK+64):m.put(addr,0,1)
        m.memory.update({c['scripts']+i:v for i,v in enumerate(script)})
        for addr in range(0x800FDC30,0x800FDC60):m.put(addr,0x5a,1)
        for addr,value,n in ((c['lease_state'],1,4),(c['lease_state']+4,TOKEN,4),(0x80116328,c['pool'],4),
             (0x800FDC48,IP,4),(0x800FEB3C,0xa3,4),(0x80101878,0,1),(0x80101880,0,1),
             (0x80100E47+64,0,1),(0x80100E3C+64,9,1),(0x80100E3D+64,7,1),
             (0x800F76D5,0,1),(0x80122AC4,0x805F0000,4),(0x805F0000,3,1)):
            m.put(addr,value,n)
        return m,a,sa,c
    def invoke(self,m,pc,*args):
        m.pc=pc;m.next_pc=pc+4;m.r[31]=STOP
        for i,v in enumerate(args):m.r[4+i]=v&0xffffffff
        saved=m.r[16:32];m.writes=[]
        for _ in range(100000):
            if m.pc==STOP:
                self.assertEqual(m.r[16:32],saved);self.assertFalse(m.load_hazards);return m.r[2]
            if m.pc==0xa0:
                self.assertEqual(m.r[9],0x2b)
                for i in range(m.r[6]):m.put(m.r[4]+i,m.r[5]&255,1)
                m.r[2]=m.r[4];m.pc=m.r[31];m.next_pc=m.pc+4
            else:m.step()
        raise AssertionError('budget')
    def test_original_start_all_four_kinds_preserves_vm_ip_and_frame(self):
        for kind,name in enumerate(KINDS):
            m,a,sa,c=self.fixture();vm=bytes(m.get(0x800FDC30+i,1)for i in range(48))
            delta=-250 if kind<2 else 0
            self.assertEqual(self.invoke(m,a.labels['start'],TOKEN,kind,2,delta),1)
            self.assertEqual(m.get(0x800FDC48),IP)
            self.assertEqual(bytes(m.get(0x800FDC30+i,1)for i in range(48)),vm)
            self.assertEqual(m.get(c['pool']+32*256+0xf0),sa.labels[name])
            self.assertEqual(m.get(0x8015BA9C),2);self.assertEqual(m.get(0x8015BAA0),delta&0xffffffff)
            ranges=((c['state'],c['state']+32),(c['pool']+32*256,c['pool']+33*256),
                    (STACK-128,STACK+16),(0x800FDC48,0x800FDC4C),(0x800FEB3C,0x800FEB40),
                    (0x8015BA9C,0x8015BAA4),(0x801598A0,0x801598AD),(0x80159B80,0x80159B87),
                    (0x8015CEE4,0x8015CEE5),(0x8015CEE8,0x8015CEE9))
            for addr,n,_ in m.writes:self.assertTrue(any(lo<=addr<addr+n<=hi for lo,hi in ranges),hex(addr))
    def test_start_admission_rejects_without_write(self):
        for args in ((0,0,2,-1),(TOKEN,4,2,0),(TOKEN,0,72,-1),(TOKEN,0,256,-1),(TOKEN,0,2,1),(TOKEN,0,2,-131072),(TOKEN,1,2,0),(TOKEN,2,2,-1),(TOKEN,3,2,-1)):
            m,a,sa,c=self.fixture();self.assertEqual(self.invoke(m,a.labels['start'],*args),0);self.assertEqual(m.writes,[])
        for mode in ('busy','poolbusy','associated'):
            m,a,sa,c=self.fixture()
            if mode=='busy':m.put(c['state'],1)
            elif mode=='poolbusy':m.put(c['pool']+0xf0,1)
            else:m.put(0x80100E47+64,1,1)
            self.assertEqual(self.invoke(m,a.labels['start'],TOKEN,0,2,-1),0);self.assertEqual(m.writes,[])
    def test_poll_waits_for_actual_native_ff_and_ready(self):
        m,a,sa,c=self.fixture();self.assertEqual(self.invoke(m,a.labels['start'],TOKEN,3,2,0),1)
        self.assertEqual(self.invoke(m,a.labels['poll'],TOKEN),1)
        self.assertEqual(self.invoke(m,a.labels['poll'],TOKEN+1),0);self.assertEqual(m.writes,[])
        # Execute actual72 ready then FF. Ready alone must not complete poll.
        self.invoke(m,0x800F0FB0,c['pool']+32*256,c['scripts'],0x80)
        self.assertEqual(self.invoke(m,a.labels['poll'],TOKEN),1)
        # This is a native-tail component test, not a full rendered MISS.
        self.invoke(m,0x800EA78C,c['pool']+32*256,0,0)
        self.assertEqual(m.get(c['pool']+32*256+0xf0),0)
        self.assertEqual(self.invoke(m,a.labels['poll'],TOKEN),2)
        self.assertEqual(m.get(c['state']),0);self.assertEqual(m.get(0x800FDC48),IP)
    def test_full_original_runner_then_driver_poll_including_detached_digits(self):
        for kind,name in enumerate(KINDS):
            m,a,sa,c=self.fixture();pool=c['pool'];pal=0x805f1000;source0=0x805f2000;source1=0x805f3000;unit=0x805f4000
            for start,size in ((pal,1024),(source0,2048),(source1,2048),(0x800FEB38,96)):
                for i in range(size):m.put(start+i,0,1)
            for address,value in ((0x801160F8,source0),(0x801160FC,source1),(0x80116178,pal),(0x800851AC,11),(0x800851B0,source0),(0x801028B4,unit)):
                m.put(address,value)
            for i in range(3):m.put(0x80080DB0+i,0,1)
            m.put(0x801028B0,1,1);m.put(unit+2*0x144,1000<<13);m.put(unit+2*0x144+4,2000)
            self.assertEqual(self.invoke(m,a.labels['start'],TOKEN,kind,2,-250 if kind<2 else 0),1)
            ff_slots=set();detached=set();memset_sizes=[];alive_checks=0
            for frame in range(200):
                m.pc=0x800E8E18;m.next_pc=m.pc+4;m.writes=[]
                for _ in range(100000):
                    if m.pc==0x800E9150:break
                    if m.pc==0x800EA78C:ff_slots.add((m.r[4]-pool)//256)
                    if m.pc==0xa0:
                        if m.r[9]==0x1b:
                            n=0
                            while m.get(m.r[4]+n,1):n+=1
                            m.r[2]=n
                        elif m.r[9]==0x2b:
                            memset_sizes.append(m.r[6])
                            self.assertTrue(pool<=m.r[4]<m.r[4]+m.r[6]<=pool+24576)
                            self.assertEqual((m.r[4]-pool)%256,0)
                            for i in range(m.r[6]):m.put(m.r[4]+i,m.r[5]&255,1)
                            m.r[2]=m.r[4]
                        else:raise AssertionError(f'unsupported BIOS{m.r[9]:x}')
                        m.pc=m.r[31];m.next_pc=m.pc+4
                    else:m.step()
                else:raise AssertionError('native runner frame budget')
                for slot in range(96):
                    at=pool+slot*256;word=m.get(at);active=m.get(at+4)&1
                    ips=(m.get(at+0xf0),m.get(at+0xf4))
                    if active or any(ips):
                        alive_checks+=1
                        self.assertGreaterEqual(slot,32)
                        self.assertEqual((word>>13)&7,0,(name,frame,slot))
                        self.assertTrue(all(not ip or c['scripts']<=ip<c['scripts']+len(sa.data) for ip in ips))
                        self.assertEqual(ips[1],0) # no secondary-stream script in these components
                for slot in range(33,96):
                    at=pool+slot*256
                    if m.get(at+0xf0) and not(m.get(at)&0x20000000):detached.add(slot)
                # Every original-runner write is inside owned pool/stack or
                # the explicitly leased shader scratch/palette. No otherpool.
                frame_ranges=((pool,pool+24576),(STACK-4096,STACK+16),
                              (0x800FEB38,0x800FEB98),(0x800FDC14,0x800FDC21),(pal,pal+1024))
                for address,n,_ in m.writes:
                    self.assertTrue(any(lo<=address<address+n<=hi for lo,hi in frame_ranges),hex(address))
                result=self.invoke(m,a.labels['poll'],TOKEN)
                if result==2:break
                self.assertEqual(result,1,(name,frame))
            else:raise AssertionError('natural native retirement never reached driverpoll')
            self.assertEqual(bytes(m.get(pool+i,1)for i in range(24576)),bytes(24576))
            self.assertIn(32,ff_slots);self.assertTrue(all(n==256 for n in memset_sizes))
            if kind==0:
                self.assertGreaterEqual(len(detached),3)
                self.assertTrue(detached<=ff_slots)
            self.assertEqual(m.get(0x800FDC48),IP);self.assertEqual(m.get(unit+2*0x144),1000<<13)
            self.assertFalse(m.load_hazards)
            RUNNER_REPORT[name]={'frames':frame+1,'live_slot_checks':alive_checks,
                'renderer_kinds':[0],'detached_slots':sorted(detached),'native_FF_slots':sorted(ff_slots),
                'memset_sizes':sorted(set(memset_sizes)), 'all_pool_bytes_zero':True,
                'all_live_IPs_inside_owned_script_range':True,'secondary_IPs_zero':True}

if __name__=='__main__':unittest.main()
