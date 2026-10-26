# SPDX-License-Identifier: MIT
"""Unintegrated adapter/native branch comparisons with synthetic VM ownership."""
import unittest
from native_mips import Machine,words
from resident_loader import sha,ORIGINAL_SHA
from test_player_decision_boundary import BOOT,MAP
import mapped_final_prompt_adapter as c
BASE,STATE,RETURN=0x80206000,0x80211000,0x81234560

def run(m,stop,budget=6000):
    for _ in range(budget):
        if m.pc==stop:return
        m.step()
    raise AssertionError('budget '+hex(m.pc))

@unittest.skipUnless(BOOT.is_file()and MAP.is_file(),'private originals unavailable')
class AdapterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.boot=BOOT.read_bytes();cls.mp=MAP.read_bytes();assert sha(cls.boot)==ORIGINAL_SHA
        cls.native=words(cls.boot[2048:],0x80030000);cls.native.update(words(cls.mp,0x80116370))
        cls.blob,cls.asm=c.generate(BASE,STATE);cls.code=dict(cls.native);cls.code.update(words(cls.blob,BASE))
        for address,pre in c.HOOKS.values():assert (cls.native[address],cls.native[address+4])==pre
    def machine(self,kind):
        m=Machine(self.code,BASE)
        m.memory.update({0x80030000+i:v for i,v in enumerate(self.boot[2048:])})
        m.memory.update({0x80116370+i:v for i,v in enumerate(self.mp)})
        for off in range(c.STATE_SIZE):m.memory[STATE+off]=0
        m.put(c.OVERLAY,1);m.put(c.DEPTH,2);m.put(c.STACK,0x80116000)
        m.put(c.STACK+4,0x801165B3 if kind==c.PLAYER else 0x80116F71)
        m.put(0x80116180,0,1);m.put(0x80100D2C,0,1);m.put(0x800FDE18,0,1)
        return m
    def sample(self,m,kind,held,input_value,expect_accept=False,mutation=None):
        m.r=[0x12340000+i for i in range(32)];m.r[0]=0;m.r[29]=0x801FF000;m.r[31]=RETURN
        name='player'if kind==c.PLAYER else'counter';reg=4 if kind==c.PLAYER else 3
        m.put(c.IP,0x8011731F if kind==c.PLAYER else 0x801174D5);m.put(c.OPCODE,0x2A if kind==c.PLAYER else 0x0E)
        m.put(0x800FDE7C,held);m.put(0x800FE030,input_value)
        m.r[reg]=input_value;m.r[2]=1;m.r[6]=1
        for off,r in [(24,31),(20,17),(16,16)]:m.put(m.r[29]+off,m.r[r])
        if mutation:mutation(m)
        n=Machine(self.native,c.HOOKS[name][0],m.r);n.memory=dict(m.memory)
        if expect_accept:n.r[reg]|=0x20
        m.pc=self.asm.labels[name];m.next_pc=m.pc+4
        stop=0x800BF2BC if kind==c.COUNTER and not(input_value&0x20)and not expect_accept and input_value==0 else RETURN
        run(n,stop);run(m,stop)
        self.assertEqual(m.r,n.r)
        def clean(mem):return {a:v for a,v in mem.items()if not(STATE<=a<STATE+c.STATE_SIZE or 0x801FEFC0<=a<0x801FF000)}
        self.assertEqual(clean(m.memory),clean(n.memory))
        self.assertFalse(m.load_hazards)
        return m
    def test_release_then_exclusive_square_accepts_once_native_abi(self):
        for kind in(c.PLAYER,c.COUNTER):
            m=self.machine(kind);self.sample(m,kind,0,0)
            self.assertEqual(m.get(STATE+c.ARMED),1)
            self.sample(m,kind,0x80,0x80,expect_accept=True)
            self.assertEqual(m.get(STATE+c.EVENT),kind);self.assertEqual(m.get(STATE+c.ARMED),0)
            self.sample(m,kind,0x80,0x80)
            self.assertEqual(m.get(STATE+c.EVENT),0)
    def test_native_circle_cancel_mixed_and_counter_queued_input(self):
        for kind in(c.PLAYER,c.COUNTER):
            for held,value in[(0x20,0x20),(0x40,0x40),(0x80,0xA0),(0x80,0xC0),(0,0x20),(0x81,0x81)]:
                with self.subTest(kind=kind,held=held,value=value):
                    m=self.machine(kind);self.sample(m,kind,0,0);self.sample(m,kind,held,value)
                    self.assertEqual(m.get(STATE+c.EVENT),0);self.assertEqual(m.get(STATE+c.ARMED),0)
    def helper(self,m,name):
        m.pc=self.asm.labels[name];m.next_pc=m.pc+4;m.r[29]=0x801FF000;m.r[31]=RETURN
        before=list(m.r);run(m,RETURN);self.assertEqual(m.r,before);self.assertFalse(m.load_hazards)
    def test_observe_keeps_only_owned_wait_and_clears_escape(self):
        for kind in(c.PLAYER,c.COUNTER):
            m=self.machine(kind);self.sample(m,kind,0,0)
            m.put(c.IP,0x8011731A if kind==c.PLAYER else 0x801174D1);m.put(c.OPCODE,0x0A)
            self.helper(m,'observe');self.assertEqual(m.get(STATE+c.ARMED),1)
            m.put(c.IP,0x801173FB);m.put(c.OPCODE,0x21)
            self.helper(m,'observe');self.assertEqual(m.get(STATE+c.ARMED),0)
            self.sample(m,kind,0x80,0x80);self.assertEqual(m.get(STATE+c.EVENT),0)
    def test_owner_generation_change_unknown_context_or_choice_fallback(self):
        for kind in(c.PLAYER,c.COUNTER):
            changes=[lambda m:m.put(c.STACK,0x80116004),lambda m:m.put(STATE+c.GEN,9),lambda m:m.put(c.OVERLAY,2),lambda m:m.put(c.DEPTH,0)]
            if kind==c.PLAYER:changes+=[lambda m:m.put(c.IP,0x801173FB),lambda m:m.r.__setitem__(6,0x41)]
            else:changes+=[lambda m:m.put(0x800FDE18,1,1)]
            for mutate in changes:
                m=self.machine(kind);self.sample(m,kind,0,0);self.sample(m,kind,0x80,0x80,mutation=mutate)
                self.assertEqual(m.get(STATE+c.EVENT),0)
    def test_arrival_held_and_player_disabled_mode_do_not_accept(self):
        for kind in(c.PLAYER,c.COUNTER):
            m=self.machine(kind);self.sample(m,kind,0x80,0x80)
            self.assertEqual(m.get(STATE+c.ARMED),0);self.assertEqual(m.get(STATE+c.EVENT),0)
        m=self.machine(c.PLAYER);self.sample(m,c.PLAYER,0,0)
        def disabled(m):m.r[6]=0x40;m.r[2]=0
        self.sample(m,c.PLAYER,0x80,0x80,mutation=disabled)
        self.assertEqual(m.get(STATE+c.EVENT),0)

    def test_reset_retires_release_arm(self):
        m=self.machine(c.PLAYER);self.sample(m,c.PLAYER,0,0)
        self.helper(m,'reset');self.assertEqual(m.get(STATE+c.GEN),1)
        self.sample(m,c.PLAYER,0x80,0x80);self.assertEqual(m.get(STATE+c.EVENT),0)

if __name__=='__main__':unittest.main()
