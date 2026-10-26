# SPDX-License-Identifier: MIT
"""Bounded original NEW task lifetime models; no GPU/frame/play verification.

Private originals required. BIOS memset is an explicit stub in retirement test.
No original game bytes are embedded and no production hooks are generated.
"""
import hashlib
import struct
import unittest
from pathlib import Path
from native_mips import Machine, words

ROOT=Path(__file__).resolve().parent.parent
BOOT=ROOT/'private/inputs/main/identity/BOOT.bin'
MAP=ROOT/'private/research/battle/main_MAP.decompressed'
STOP=0x81234560
POOL=0x80230000 # synthetic fixture, NOT proposed production placement

@unittest.skipUnless(BOOT.is_file() and MAP.is_file(),'private originals unavailable')
class LifetimeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.boot=BOOT.read_bytes();cls.map=MAP.read_bytes()
        assert hashlib.sha256(cls.boot).hexdigest()=='72062905696ec39575ed3593f3d3a93f6fc330263d7f1328afb76e737ac05a50'
        assert hashlib.sha256(cls.map).hexdigest()=='32efe62514e7f78bd99c54489b6818c5bb349445f56fa9a4d74fbd3802beeeab'
    def machine(self,start,end,map=False):
        data=self.map if map else self.boot[2048:]
        base=0x80116370 if map else 0x80030000
        m=Machine(words(data[start-base:end-base],start),start)
        m.r[29]=0x801ff000;m.r[31]=STOP
        return m
    def run_native(self,m,budget=20000):
        for _ in range(budget):
            if m.pc==STOP:break
            m.step()
        self.assertEqual(m.pc,STOP);self.assertFalse(m.load_hazards)
    def test_queue_geometry_and_append(self):
        self.assertEqual((0x8015bcdc-0x8015ba9c)//8,72)
        # Last valid pending slot is 71; append itself does NOT check bounds.
        for count in (0,70):
            m=self.machine(0x8014f030,0x8014f084,True)
            m.put(0x8015bcdc,count);m.r[4:7]=[7,0x50,0xffffff9c]
            self.run_native(m);addr=0x8015ba9c+(count+1)*8
            self.assertEqual(m.get(0x8015bcdc),count+1)
            self.assertEqual(m.get(addr,2),7)
            self.assertEqual(m.get(addr+2,1),0x50)
            self.assertEqual(m.get(addr+4),0xffffff9c)
    def test_wait_handshake_is_not_task_retirement(self):
        for flag in (0,1):
            m=self.machine(0x800ebe10,0x800ebe94)
            m.put(0x800fdc48,0x80220000);m.put(0x80220001,0x80,1)
            m.put(0x800feb3c,flag|0x200)
            self.run_native(m)
            self.assertEqual(m.r[2],0x6002 if flag else 0)
            self.assertEqual(m.get(0x800feb3c),0x200)
            # This function knows no slot pointers, active bits, GPU state.
    def test_graphics_signal_preserves_other_bits(self):
        for operand,expect in ((0x80,0x201),(0,0x200),(0x81,0x203)):
            m=self.machine(0x800f0fb0,0x800f100c)
            m.put(0x800feb3c,0x201);m.r[5]=0x80220000;m.r[6]=operand
            self.run_native(m);self.assertEqual(m.get(0x800feb3c),expect)
            self.assertEqual(m.r[2],0x80220001)
    def test_callback_registration_and_static_frame_order(self):
        for index,target in ((1,0x800e8ae4),(2,0x80037f84)):
            m=self.machine(0x80032764,0x8003277c)
            m.r[4:6]=[index,target];self.run_native(m)
            self.assertEqual(m.get(0x80115eac+index*4),target)
        def word(address):return struct.unpack_from('<I',self.boot,address-0x80030000+2048)[0]
        def jal(address):return (3<<26)|((address>>2)&0x3ffffff)
        self.assertEqual(word(0x80031bdc),jal(0x80031e40))
        self.assertEqual(word(0x80032078),jal(0x800b6e90))
        # callback loop's jalr follows main per-frame call in the same main loop.
        self.assertEqual(word(0x80031bf8),(2<<21)|(31<<11)|9)
        self.assertEqual(word(0x800eaacc),jal(0x80032764))
        self.assertEqual(word(0x800eaadc),jal(0x80032764))

    def test_renderer_ff_retires_owned_descendants(self):
        m=self.machine(0x800ea78c,0x800ea918)
        m.put(0x80116328,POOL)
        for offset in range(0x200):m.put(m.r[29]-0x200+offset,0,1)
        for offset in range(96*256):m.put(POOL+offset,0,1)
        # slot0 parent; slot2 linked child; slot3 linked grandchild; slot4 unrelated.
        for index,parent in ((0,None),(2,0),(3,2),(4,None)):
            slot=POOL+index*256;m.put(slot+4,1);m.put(slot+0xf0,0x8011ed38)
            m.put(slot,0x20000000 if parent is not None else 0)
            if parent is not None:m.put(slot+8,parent,1)
        m.r[4]=POOL;cleared=[]
        for _ in range(20000):
            if m.pc==STOP:break
            if m.pc==0x80056b64: # explicit BIOS memset stub, not a GPU flush
                address,value,size=m.r[4:7]
                self.assertEqual(value,0);self.assertEqual(size,256)
                cleared.append(address)
                for i in range(size):m.put(address+i,0,1)
                m.r[2]=address;m.pc=m.r[31];m.next_pc=m.pc+4
            else:m.step()
        self.assertEqual(m.pc,STOP);self.assertFalse(m.load_hazards)
        self.assertEqual(set(cleared),{POOL,POOL+512,POOL+768})
        for address in cleared:self.assertEqual(m.get(address+4),0);self.assertEqual(m.get(address+0xf0),0)
        self.assertEqual(m.get(POOL+1024+4),1)
        self.assertEqual(m.get(0x800feb96,2),1);self.assertEqual(m.r[2],0)

if __name__=='__main__':unittest.main()
