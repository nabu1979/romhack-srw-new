# SPDX-License-Identifier: MIT
"""Actual original instruction comparisons on synthetic state; not game execution."""
import unittest
from pathlib import Path
from native_mips import Machine, words
from resident_loader import ORIGINAL_SHA, sha
from skip_single_press import *

ROOT=Path(__file__).resolve().parent.parent
BOOT=ROOT/'private/inputs/main/identity/BOOT.bin'
MAP=ROOT/'private/research/battle/main_MAP.decompressed'
RETURN=0x81234560


def run(m,stop=RETURN,budget=3000):
    for _ in range(budget):
        if m.pc==stop:return m
        m.step()
    raise AssertionError('budget '+hex(m.pc))


def clean(memory,sp):
    return {a:v for a,v in memory.items()
            if not (STATE<=a<STATE_END or sp-FRAME<=a<sp)}


class GenerationTests(unittest.TestCase):
    def test_codegen_and_rejection(self):
        b,a=generate()
        self.assertLessEqual(len(b),65536)
        self.assertEqual(a.labels['branch'],ENTRY)
        self.assertEqual(len(set(a.labels[name]for name in HOOKS)),6)
        with self.assertRaises(ValueError):contract(b'unknown',b'unknown')


@unittest.skipUnless(BOOT.is_file(),'private original unavailable')
class NativeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.boot=BOOT.read_bytes()
        assert sha(cls.boot)==ORIGINAL_SHA
        cls.native=words(cls.boot[2048:],0x80030000)
        cls.core,cls.asm=generate()
        cls.patched=dict(cls.native);cls.patched.update(words(cls.core,ENTRY))
        for name,(address,pre) in HOOKS.items():
            assert (cls.native[address],cls.native[address+4])==pre
            cls.patched[address]=(2<<26)|((cls.asm.labels[name]>>2)&0x3FFFFFF)
            cls.patched[address+4]=0

    def machine(self,name,patched=True):
        regs=[0x13400000+i*0x101 for i in range(32)]
        regs[0],regs[29],regs[31]=0,0x801FF000,RETURN
        m=Machine(self.patched if patched else self.native,HOOKS[name][0],regs)
        for off in range(0,STATE_END-STATE,4):m.put(STATE+off,0)
        for address,value in [(IP,0x80074046),(OPCODE,0x93),(DEPTH,3),(OVERLAY,1),
                              (HELD,0),(CONDITION,0xA5A50001)]:m.put(address,value)
        for i in range(16):m.put(STACK+i*4,0x80116500+i*4)
        m.put(STACK+8,0x80116F99)
        m.put(0x80074046,3,2)
        for i in range(256):m.put(0x800FED60+i,i,1)
        return m

    def clone(self,m):
        n=Machine(self.native,m.pc,m.r)
        n.memory=dict(m.memory)
        return n

    def compare(self,m,n,stop=RETURN):
        sp=m.r[29];run(n,stop);run(m,stop)
        self.assertEqual(m.r,n.r)
        self.assertEqual(clean(m.memory,sp),clean(n.memory,sp))
        self.assertFalse(m.load_hazards)
        self.assertEqual((m.lo,m.hi),(n.lo,n.hi))

    def arm(self,m,stage=3):
        for off,value in [(GEN,7),(REQUEST_GEN,7),(VALID,1),(STAGE,stage)]:m.put(STATE+off,value)

    def poll(self,choice=0,window=0,row=0,input=0,edge=True):
        m=self.machine('poll');m.put(IP,0x801174D5);m.put(OPCODE,0x0E)
        m.put(STACK+8,0x80116F71)
        m.put(0x80116180,window,1);m.put(0x80100D2C+window,row,1);m.put(0x800FDE18+row,choice,1)
        m.r[3]=input
        # Hook is inside original poll frame. Its native epilogue is preserved.
        m.put(m.r[29]+24,RETURN);m.put(m.r[29]+20,m.r[17]);m.put(m.r[29]+16,m.r[16])
        m.put(STATE+EPOCH,11);m.put(STATE+EDGE,11 if edge else 10)
        m.put(STATE+GEN,7);m.put(STATE+EDGE_VALID,int(edge))
        return m

    def test_poll_accept_and_byte_indices(self):
        for window,row in [(0,0),(1,2),(255,255)]:
            m=self.poll(window=window,row=row);n=self.clone(m)
            n.r[3]|=0x20
            self.compare(m,n)
            self.assertEqual(m.r[2],0x5000)
            self.assertEqual(m.get(STATE+VALID),1)
            self.assertEqual(m.get(STATE+STAGE),1)
            self.assertEqual(m.get(STATE+USED),11)
            self.assertEqual(m.get(STATE+REQUEST_GEN),7)
            self.assertEqual(m.get(0x800FE030),0x20)

    def test_poll_rejections_and_cancel(self):
        for case in ['cancel','choice','staleedge','usededge','caller','overlay','depth','ip','opcode']:
            with self.subTest(case=case):
                # Nativeconfirm20 keeps baseline bounded and returns normally.
                m=self.poll(input=0x20);self.arm(m,1)
                if case=='cancel':m.r[3]=0x40
                if case=='choice':m.put(0x800FDE18,1,1)
                if case=='staleedge':m.put(STATE+EDGE,10)
                if case=='usededge':m.put(STATE+USED,11)
                if case=='caller':m.put(STACK+8,0x80117340)
                if case=='overlay':m.put(OVERLAY,2)
                if case=='depth':m.put(DEPTH,0)
                if case=='ip':m.put(IP,0x801174D7)
                if case=='opcode':m.put(OPCODE,0x0F)
                n=self.clone(m);self.compare(m,n)
                self.assertEqual(m.get(STATE+VALID),0)
                if case=='cancel':self.assertEqual(m.r[2],0x5002)

    def test_raw_edge_not_repeat_and_mapped_call_untouched(self):
        for old,new,repeat,count,raw in [(0,0x80,0,0,True),(0x80,0x80,0x80,1,True),
                                         (0x80,0,0,0,True),(0,0x80,0,0,False)]:
            m=self.machine('raw')
            m.r[4]=new;m.r[5]=0x800FE050 if raw else 0x800FEBF0
            m.r[6]=HELD if raw else 0x800FDE7C
            m.put(m.r[6],old)
            for off,val in [(0,repeat),(4,repeat),(8,count)]:m.put(m.r[5]+off,val)
            m.put(0x8011618C,24);m.put(0x800FDDB0,4)
            n=self.clone(m);self.compare(m,n)
            self.assertEqual(m.get(STATE+EPOCH),1 if raw else 0)
            self.assertEqual(m.get(STATE+EDGE),1 if raw and new&~old&0x80 else 0)

    def test_no_input_and_epoch_wrap_do_not_accept(self):
        m=self.poll(input=0,edge=False);self.arm(m,1)
        n=self.clone(m);self.compare(m,n,0x800BF2BC)
        self.assertEqual(m.get(STATE+VALID),0)
        # Old EDGE=0 must not become a new press when the sample counter wraps.
        m=self.machine('raw');m.r[4]=0;m.r[5]=0x800FE050;m.r[6]=HELD
        for off in (0,4,8):m.put(m.r[5]+off,0)
        m.put(0x8011618C,24);m.put(0x800FDDB0,4)
        m.put(STATE+EPOCH,0xFFFFFFFF);m.put(STATE+EDGE,0);m.put(STATE+EDGE_VALID,1)
        run(m)
        self.assertEqual(m.get(STATE+EPOCH),0)
        self.assertEqual(m.get(STATE+EDGE_VALID),0)

    def test_press_release_receipt_boundary_sequence(self):
        # Each boundary is synthetic: no claim that we executed intervening
        # menus/calculation. Actual raw/poll/dispatch/93 instructions run.
        m=self.poll()
        for off in (EPOCH,EDGE,USED,EDGE_VALID):m.put(STATE+off,0)
        def enter(name):
            m.pc=HOOKS[name][0];m.next_pc=m.pc+4;m.r[31]=RETURN
        def sample(value):
            enter('raw');m.r[4]=value;m.r[5]=0x800FE050;m.r[6]=HELD
            for off in (0,4,8):m.put(m.r[5]+off,0)
            m.put(0x8011618C,24);m.put(0x800FDDB0,4)
            run(m)
        sample(0x80)
        self.assertEqual(m.get(STATE+EDGE_VALID),1)
        enter('poll');m.r[3]=0;run(m)
        self.assertEqual(m.get(STATE+VALID),1)
        self.assertEqual(m.get(STATE+STAGE),1)
        sample(0)  # Release before animation entry, request must survive.
        self.assertEqual(m.get(HELD),0)
        self.assertEqual(m.get(STATE+VALID),1)
        for ip,op,stage in [(0x8011754F,8,1),(0x80116F97,0x3C,2),(0x80116F98,7,3)]:
            m.put(IP,ip);m.put(OPCODE,op);enter('dispatch')
            run(m,HOOKS['dispatch'][0]+12)
            self.assertEqual(m.get(STATE+STAGE),stage)
            self.assertEqual(m.get(STATE+VALID),1)
        m.put(IP,0x80074046);m.put(OPCODE,0x93);m.put(STACK+8,0x80116F99)
        enter('branch');run(m)
        self.assertEqual(m.get(IP),0x80074048)
        self.assertEqual(m.get(STATE+VALID),0)
        # Even if the same native caller returns again, a released button and
        # consumed receipt cannot skip another battle.
        m.put(IP,0x80074046);enter('branch');run(m)
        self.assertEqual(m.get(IP),0x80074049)

    def test_branch_once_and_fallback(self):
        for case in ['match','nomatch','gen','stage','caller','depth0','depth17','overlay','ip','opcode','condition']:
            with self.subTest(case=case):
                m=self.machine('branch');self.arm(m)
                if case=='nomatch':m.put(STATE+VALID,0)
                if case=='gen':m.put(STATE+REQUEST_GEN,6)
                if case=='stage':m.put(STATE+STAGE,2)
                if case=='caller':m.put(STACK+8,0x80117340)
                if case=='depth0':m.put(DEPTH,0)
                if case=='depth17':m.put(DEPTH,17)
                if case=='overlay':m.put(OVERLAY,2)
                if case=='ip':m.put(IP,0x80074060);m.put(0x80074060,3,2)
                if case=='opcode':m.put(OPCODE,0x92)
                if case=='condition':m.put(CONDITION,0xA5A50000)
                n=self.clone(m)
                if case=='match':n.put(0x80074046,2,2)
                run(n);run(m)
                if case=='match':n.put(0x80074046,3,2)
                self.assertEqual(m.r,n.r)
                self.assertEqual(clean(m.memory,0x801FF000),clean(n.memory,0x801FF000))
                self.assertEqual(m.get(STATE+VALID),0)
                self.assertFalse(m.load_hazards)
                # Second call must use original93 even with all context reused.
                m.pc=HOOKS['branch'][0];m.next_pc=m.pc+4;m.put(IP,0x80074046)
                n=self.clone(m);self.compare(m,n)

    def test_dispatch_whitelist_stages_and_bypass(self):
        cases=[(1,0x801174E2,0x0F,1),(1,0x8011754F,8,1),(1,0x80116F72,3,1),
               (1,0x80116F75,0x72,0),(1,0x801174D4,0x0E,0),(1,0x80117341,0x0F,0),
               (1,0x80116F97,0x3C,2),(2,0x80116F98,7,3),(2,0x80116F97,0x3C,0),
               (3,0x80074046,0x93,3),(3,0x80116F9A,0x20,0)]
        for stage,ip,op,expected in cases:
            with self.subTest(stage=stage,ip=hex(ip)):
                m=self.machine('dispatch');self.arm(m,stage);m.put(IP,ip);m.put(OPCODE,op)
                n=self.clone(m);self.compare(m,n,HOOKS['dispatch'][0]+12)
                self.assertEqual(m.get(STATE+VALID),int(expected!=0))
                self.assertEqual(m.get(STATE+STAGE),expected)

    def test_root_restore_invalidation_and_initializer(self):
        for name in ('root','restore'):
            m=self.machine(name);self.arm(m);m.put(0x8007253C,0x80120000)
            m.put(STATE+EPOCH,19)
            n=self.clone(m);self.compare(m,n,HOOKS[name][0]+12)
            self.assertEqual(m.get(STATE+VALID),0)
            self.assertEqual(m.get(STATE+GEN),8)
            self.assertEqual(m.get(STATE+USED),19)
        m=self.machine('branch');m.pc=self.asm.labels['init'];m.next_pc=m.pc+4
        for off in range(0,STATE_END-STATE,4):m.put(STATE+off,0xDEADBEEF)
        regs=list(m.r);run(m)
        regs[2]=1;self.assertEqual(m.r,regs)
        self.assertTrue(all(m.get(STATE+off)==0 for off in range(0,STATE_END-STATE,4)))
        self.assertFalse(m.load_hazards)

    @unittest.skipUnless(MAP.is_file(),'private MAP unavailable')
    def test_stock_return_and_loader_contract(self):
        from build_mem8_diagnostic import BOOT_OFFSET,BEFORE,AFTER
        from verify_battle_guard import create,run_to
        target=bytearray(self.boot)
        self.assertEqual(target[BOOT_OFFSET:BOOT_OFFSET+4],BEFORE)
        target[BOOT_OFFSET:BOOT_OFFSET+4]=AFTER
        core,c=contract(self.boot,bytes(target))
        self.assertEqual(len(c['patches']),12)
        self.assertEqual(c['metadata_ranges'],[(STATE,STATE_END)])
        self.assertEqual(c['init_entry'],self.asm.labels['init'])
        mp=MAP.read_bytes()
        self.assertEqual(sha(mp),'32efe62514e7f78bd99c54489b6818c5bb349445f56fa9a4d74fbd3802beeeab')
        m=create(self.boot[2048:],mp,0x93,0x80074046)
        m.code.update(self.patched)
        for off in range(0,STATE_END-STATE,4):m.put(STATE+off,0)
        self.arm(m);m.put(OVERLAY,1)
        flags=bytes(m.get(0x800FED60+i,1)for i in range(256))
        stack=bytes(m.get(STACK+i,1)for i in range(16))
        run_to(m,0x20,0x80116F9A)
        self.assertIn(0x800B72CC,m.executed)
        self.assertEqual(m.get(DEPTH),2)
        self.assertEqual(m.get(CONDITION),0xA5A5A5A1)
        self.assertEqual(m.get(STATE+VALID),0)
        self.assertEqual(flags,bytes(m.get(0x800FED60+i,1)for i in range(256)))
        self.assertEqual(stack,bytes(m.get(STACK+i,1)for i in range(16)))
        self.assertFalse(m.load_hazards)

if __name__=='__main__':unittest.main()
