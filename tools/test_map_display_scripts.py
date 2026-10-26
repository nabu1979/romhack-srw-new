# SPDX-License-Identifier: MIT
"""Native graphics components and self-authored bytecode; not GPU/gameplay."""
import struct,unittest
from pathlib import Path
from map_display_scripts import generate,NUMBER_CONFIG,GAUGE_CONFIG
from test_map_display_components import DivisionMachine,load_code,BOOT,MAP
STOP=0x81234560;SLOT=0x80542000;STACK=0x8054f000;PAL=0x80550000;GROUP1=0x80551000;GROUP7=0x80552000

class ArithmeticMachine(DivisionMachine):
    def step(self):
        w=self.code[self.pc]
        if w>>26==0 and w&63==25:
            assert self.pending_load is None
            product=self.r[(w>>21)&31]*self.r[(w>>16)&31]
            self.lo=product&0xffffffff;self.hi=(product>>32)&0xffffffff
            self.executed.append(self.pc);self.pc,self.next_pc=self.next_pc,self.next_pc+4
        else:super().step()

RUNNER_REPORT={}

class ScriptTests(unittest.TestCase):
    def test_unsigned_multiply_adapter(self):
        r=[0]*32;r[4]=0xffffffff;r[5]=2
        m=ArithmeticMachine({0:(4<<21)|(5<<16)|25},0,r);m.step()
        self.assertEqual((m.hi,m.lo),(1,0xfffffffe))
    def test_deterministic_bounds_and_relative_targets(self):
        blob,s=generate();self.assertEqual(blob,generate()[0])
        for off,origin,label in s.fix:self.assertEqual(origin+struct.unpack_from('<h',blob,off)[0],s.labels[label])
        for row in s.rows:
            self.assertNotIn(row['operation'],('main broad init','graphics decode','graphics release arena'))
        self.assertEqual(blob[s.labels['main_gauge']-s.base-1],8)
        self.assertTrue(all(blob[row['address']-s.base+2]==0x80 for row in s.rows if row['operation']=='main allocate free slot80'))
        for kw in ({'base':0x80100000},{'base':0x80530001},{'end':0x80530004}):
            with self.assertRaises(ValueError):generate(**kw)

@unittest.skipUnless(BOOT.is_file() and MAP.is_file(),'private originals unavailable')
class NativeTests(unittest.TestCase):
    def fixture(self,config=NUMBER_CONFIG):
        m=ArithmeticMachine(load_code(),0,[0]*32)
        b=BOOT.read_bytes()[2048:];m.memory.update({0x80030000+i:v for i,v in enumerate(b)})
        for lo,hi in ((SLOT,SLOT+256),(STACK-4096,STACK+64),(PAL,PAL+1024),(GROUP1,GROUP1+2048),(GROUP7,GROUP7+2048)):
            m.memory.update({i:0 for i in range(lo,hi)})
        for i in range(1024):m.put(GROUP7+i*2,i,2)
        for addr,value in [(0x801160F8,GROUP1),(0x801160FC,GROUP7),(0x80116178,PAL)]:m.put(addr,value)
        m.put(0x801598AC,config[0],1)
        for i,v in enumerate(config[1:]):m.put(0x80159B80+i,v,1)
        m.put(0x8015BAA0,-250);m.put(0x800FEB40,0);m.put(0x800FDC14,0);m.put(0x800FDC18,0)
        return m
    def invoke(self,m,pc,a1=0x80560000,a2=0):
        m.pc=pc;m.next_pc=pc+4;m.r[4]=SLOT;m.r[5]=a1;m.r[6]=a2;m.r[29]=STACK;m.r[31]=STOP
        m.put(a1,0,4);bios=[]
        for _ in range(100000):
            if m.pc==STOP:return bios
            if m.pc==0xa0:
                bios.append(m.r[9])
                if m.r[9]==0x1b:
                    n=0
                    while m.get(m.r[4]+n,1):n+=1
                    m.r[2]=n
                elif m.r[9]==0x2b:
                    for i in range(m.r[6]):m.put(m.r[4]+i,m.r[5]&255,1)
                    m.r[2]=m.r[4]
                else:raise AssertionError(f'unsupported BIOS A0 {m.r[9]:x}')
                m.pc=m.r[31];m.next_pc=m.pc+4
            else:m.step()
        raise AssertionError('budget')
    def test_native_number_init_actual_formatter(self):
        m=self.fixture();bios=self.invoke(m,0x800f4714)
        self.assertEqual(m.get(0x800FDC14,1),3);self.assertEqual(m.get(0x800FEB40,2),3)
        self.assertEqual(m.get(0x800FDC18),(-250)&0xffffffff)
        self.assertEqual(bios,[0x1b]);self.assertFalse(m.load_hazards)
    def assert_writes(self,m,ranges):
        for addr,n,v in m.writes:
            self.assertTrue(any(lo<=addr<addr+n<=hi for lo,hi in ranges),(hex(addr),n))
    def test_four_native_bodies_write_sets_and_no_unit_write(self):
        m=self.fixture();self.invoke(m,0x800f4714)
        self.assert_writes(m,((STACK-1024,STACK+16),(0x800FDC14,0x800FDC15),(0x800FDC18,0x800FDC1C),(0x800FEB40,0x800FEB42),(PAL+2,PAL+4)))
        m.writes=[];self.invoke(m,0x800f4800)
        self.assertEqual(m.get(SLOT+6,2),55) # '2'+5 = frame55
        self.assert_writes(m,((STACK-1024,STACK+16),(SLOT+6,SLOT+8),(0x800FEB96,0x800FEB98)))
        m=self.fixture(GAUGE_CONFIG);unit=0x80570000
        m.put(0x8015BA9C,2,1);m.put(0x80100E47+2*32,0,1);m.put(0x801028B4,unit)
        m.put(unit+2*0x144,1000<<13);m.put(unit+2*0x144+4,2000)
        self.invoke(m,0x800f49ec);self.assertEqual(m.get(0x800FDC14,1),8);self.assertEqual(m.get(0x800FEB40,2),2)
        self.assert_writes(m,((0x800FDC14,0x800FDC15),(0x800FEB40,0x800FEB42)))
        m.writes=[];self.invoke(m,0x800f4c5c)
        self.assertEqual(m.get(0x800FDC14,1),7);self.assertEqual(m.get(unit+2*0x144),1000<<13)
        self.assert_writes(m,((STACK-128,STACK+16),(0x800FDC14,0x800FDC15),(PAL+0xe2,PAL+0xf2),(PAL+0x102,PAL+0x112)))
        self.assertFalse(m.load_hazards)
    def test_native_task_runner_new_number_and_gauge_scripts_to_retirement(self):
        for kind,config in (('number',NUMBER_CONFIG),('gauge',GAUGE_CONFIG),('gauge_zero',GAUGE_CONFIG),('miss',NUMBER_CONFIG)):
            m=self.fixture(config);blob,s=generate();pool=0x80540000;unit=0x80570000
            m.memory.update({s.base+i:v for i,v in enumerate(blob)})
            for addr in range(pool,pool+96*256):m.put(addr,0,1)
            for addr in range(0x800FEB38,0x800FEBA0):m.put(addr,0,1)
            m.put(0x80116328,pool);m.put(0x801028B0,1,1)
            m.put(0x800851AC,11);m.put(0x800851B0,GROUP1)
            for i in range(3):m.put(0x80080DB0+i,0,1)
            m.put(pool+32*256+4,1);m.put(pool+32*256+0xf0,s.labels[kind])
            m.put(0x8015BA9C,2,1);m.put(0x80100E47+2*32,0,1);m.put(0x801028B4,unit)
            if kind=='gauge_zero':m.put(0x8015BAA0,0)
            m.put(unit+2*0x144,1000<<13);m.put(unit+2*0x144+4,2000)
            m.r[29]=STACK;seen=set();bios=set();m.writes=[];miss_frames=[]
            for frame in range(200):
                m.pc=0x800E8E18;m.next_pc=m.pc+4
                for _ in range(100000):
                    if m.pc==0x800E9150:break
                    if m.pc==0xa0:
                        bios.add(m.r[9]);fn=m.r[9]
                        if fn==0x1b:
                            n=0
                            while m.get(m.r[4]+n,1):n+=1
                            m.r[2]=n
                        elif fn==0x2b:
                            for i in range(m.r[6]):m.put(m.r[4]+i,m.r[5]&255,1)
                            m.r[2]=m.r[4]
                        else:raise AssertionError(f'unsupported BIOS A0 {fn:x}')
                        m.pc=m.r[31];m.next_pc=m.pc+4
                    else:
                        if m.pc in (0x800f4714,0x800f4800,0x800f49ec,0x800f4c5c,0x800ea78c):seen.add(m.pc)
                        try:m.step()
                        except Exception as e:raise AssertionError((kind,frame,hex(m.pc),e)) from e
                else:raise AssertionError('native frame instruction budget')
                if kind=='miss' and m.get(pool+32*256+0xf0):
                    miss_frames.append(m.get(pool+32*256+6,2))
                    self.assertEqual(m.get(pool+32*256+0x14),(-16*256)&0xffffffff)
                    self.assertEqual(m.get(pool+32*256+0x18),(-16*256)&0xffffffff)
                active=[i for i in range(96) if m.get(pool+i*256+0xf0) or m.get(pool+i*256+0xf4)]
                if not active:break
            else:raise AssertionError('script did not retire')
            RUNNER_REPORT[kind]={'frames':frame+1,'visible_frame127_yields':len(miss_frames),'native_FF_seen':0x800ea78c in seen,'all_task_IPs_retired':not active}
            self.assertIn(0x800ea78c,seen);self.assertEqual(m.get(0x800FEB3C)&1,1)
            self.assertEqual(m.get(unit+2*0x144),1000<<13)
            if kind=='gauge_zero':
                self.assertEqual([m.get(PAL+0xe2+2*i,2)for i in range(8)],list(range(129,137)))
                self.assertEqual([m.get(PAL+0x102+2*i,2)for i in range(8)],list(range(1,9)))
            self.assertTrue(bios<={0x1b,0x2b});self.assertFalse(m.load_hazards)
            self.assert_writes(m,((pool,pool+96*256),(STACK-4096,STACK+16),(0x800FEB38,0x800FEB98),(0x800FDC14,0x800FDC21),(PAL,PAL+1024)))
            if kind=='miss':
                self.assertTrue(miss_frames and all(f==127 for f in miss_frames))
                self.assertGreaterEqual(len(miss_frames),20)
                self.assertTrue(seen.isdisjoint({0x800f4714,0x800f4800,0x800f49ec,0x800f4c5c}))
            else:self.assertTrue({0x800f4714,0x800f4800}<=seen if kind=='number' else {0x800f49ec,0x800f4c5c}<=seen)

    def test_native_main_start_uses_free32_and_exact_relative_target(self):
        for kind,operation in [('number','main allocate free slot80'),('miss','main miss allocate free slot80')]:
            m=self.fixture();blob,s=generate();pool=0x80540000
            m.memory.update({s.base+i:v for i,v in enumerate(blob)})
            for addr in range(pool,pool+96*256):m.put(addr,0,1)
            m.put(pool+4,1) # busy fixed slot0 must not be replaced
            before=bytes(m.get(pool+i,1)for i in range(256))
            m.put(0x80116328,pool);m.put(0x8015BA9C,2,1)
            for addr,value,n in ((0x80101878,0,1),(0x80101880,0,1),(0x80100E47+64,0,1),(0x80100E3C+64,9,1),(0x80100E3D+64,7,1),(0x800F76D5,0,1),(0x80122AC4,0x80578000,4),(0x80578000,3,1)):
                m.put(addr,value,n)
            row=next(r for r in s.rows if r['operation']==operation)
            m.put(0x800FDC48,row['address']+1)
            self.invoke(m,0x8014CDF0)
            self.assertEqual(m.r[2],0x6008)
            self.assertEqual(m.get(pool+32*256+0xf0),s.labels[kind])
            self.assertEqual(bytes(m.get(pool+i,1)for i in range(256)),before)
            self.assert_writes(m,((pool+32*256,pool+33*256),(STACK-128,STACK+16),(0x801598A0,0x801598AC),(0x8015CEE4,0x8015CEE5),(0x8015CEE8,0x8015CEE9)))
            self.assertFalse(m.load_hazards)

    def test_native_decimal_boundaries_zero_and_six_digits(self):
        for amount in (0,1,-1,-9,-10,-99999,-131071):
            m=self.fixture();m.put(0x8015BAA0,amount)
            self.invoke(m,0x800f4714)
            self.assertEqual(m.get(0x800FDC14,1),len(str(abs(amount))))
            self.assertEqual(m.get(0x800FEB40,2),len(str(abs(amount))))
            self.assert_writes(m,((STACK-1024,STACK+16),(0x800FDC14,0x800FDC15),(0x800FDC18,0x800FDC1C),(0x800FEB40,0x800FEB42),(PAL+2,PAL+4)))
