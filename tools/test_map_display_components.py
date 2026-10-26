# SPDX-License-Identifier: MIT
"""Original NEW display preparation on synthetic state; no GPU/gameplay claim."""
from pathlib import Path
import unittest
from native_mips import Machine, words, signed
from resident_loader import ORIGINAL_SHA, sha
ROOT=Path(__file__).resolve().parent.parent
BOOT=ROOT/'private/inputs/main/identity/BOOT.bin'
MAP=ROOT/'private/research/battle/main_MAP.decompressed'
STOP=0x81234560
UNIT=0x80170000

class DivisionMachine(Machine):
    """Diagnostic-only nonzero DIV/DIVU, not a change to shared CPU model."""
    def step(self):
        w=self.code[self.pc]
        if w>>26==0 and w&63 in (26,27):
            assert self.pending_load is None, 'division adapter excludes pending loads'
            x=self.r[(w>>21)&31]; y=self.r[(w>>16)&31]
            if w&63==26:x,y=signed(x),signed(y)
            if not y:raise ZeroDivisionError('native gauge requires positive maximum')
            q=abs(x)//abs(y)
            if (x<0)!=(y<0):q=-q
            self.lo=q&0xffffffff; self.hi=(x-q*y)&0xffffffff
            self.executed.append(self.pc)
            self.pc,self.next_pc=self.next_pc,(self.next_pc+4)&0xffffffff
        else:super().step()

def run(m):
    for _ in range(3000):
        if m.pc==STOP:return
        m.step()
    raise AssertionError('budget')

def load_code():
    b=BOOT.read_bytes();p=MAP.read_bytes()
    assert sha(b)==ORIGINAL_SHA
    assert sha(p)=='32efe62514e7f78bd99c54489b6818c5bb349445f56fa9a4d74fbd3802beeeab'
    c=words(b[2048:],0x80030000);c.update(words(p,0x80116370));return c

def gauge(code,hp,maximum,delta,associated=False):
    r=[0]*32;r[5]=0x8011ED70;r[6]=0;r[31]=STOP
    m=DivisionMachine(code,0x800F49EC,r)
    m.put(0x8015BA9C,2,1);m.put(0x80100E47+2*32,int(associated),1)
    m.put(0x80100E49+2*32,3,1);m.put(0x801598AC,0x28,1)
    m.put(0x801028B4,UNIT)
    for actor in (2,3):
        m.put(UNIT+actor*0x144,hp<<13)
        m.put(UNIT+actor*0x144+4,maximum)
    m.put(0x8015BAA0,delta);m.put(0x800FEB40,0,2);m.put(0x800FDC14,0,1)
    before={a:v for a,v in m.memory.items() if UNIT<=a<UNIT+0x1000}
    run(m)
    assert before=={a:v for a,v in m.memory.items() if UNIT<=a<UNIT+0x1000}
    assert all(a in (0x800FEB40,0x800FDC14) for a,n,v in m.writes)
    assert not m.load_hazards
    return {'hp':hp,'maximum':maximum,'delta':delta,'associated':associated,
            'initial_gauge_steps':m.get(0x800FDC14,1),'animation_steps':m.get(0x800FEB40,2),
            'unit_state_unchanged':True,'instructions':len(m.executed)}

def queue_case(code,display_gate,damage):
    r=[0]*32;r[29]=0x801FF000;r[31]=STOP
    m=Machine(code,0x801438E4,r)
    for a,v,n in [(0x80116188,1,1),(0x80116189,2,1),(0x801028B4,UNIT,4),
                  (0x80100E30,0,1),(UNIT+0x144+0x22,1,2),
                  (0x80095738,0x80180000,4),(0x80180004,0x100,4),
                  (0x80180104,0,1),(0x800FDD00,0x800 if display_gate else 0,4),
                  (0x800FDD08,damage,4),(0x8015BA98,0,1),
                  (UNIT+2*0x144,1000<<13,4),(0x8015BCDC,0,4)]:m.put(a,v,n)
    before=m.get(UNIT+2*0x144)
    run(m)
    expected=bool(display_gate and damage)
    assert m.get(0x8015BCDC)==int(expected)
    assert m.get(UNIT+2*0x144)==before
    if expected:
        assert m.get(0x8015BAA4,2)==2
        assert m.get(0x8015BAA6,1)==0x54
        assert signed(m.get(0x8015BAA8))==-damage
    assert not m.load_hazards
    return {'display_gate0800':display_gate,'damage':damage,'queued':expected,
            'queue_type': '54' if expected else None,'unit_hp_unchanged':True,
            'instructions':len(m.executed)}

def results():
    c=load_code()
    return {'gauge':[gauge(c,*args) for args in [(1000,2000,-250),(1000,2000,-3000),
        (1000,2000,0),(1000,2000,2500),(0,2000,-10),(1000,2000,-250,True)]],
        'queue':[queue_case(c,h,d) for h,d in [(False,0),(True,0),(True,250),(True,1500)]]}

class DivisionTests(unittest.TestCase):
    def test_signed_and_unsigned(self):
        for fn,x,y,q,rem in [(26,-7,3,-2,-1),(26,7,-3,-2,1),(27,0xffffffff,3,1431655765,0)]:
            r=[0]*32;r[4]=x&0xffffffff;r[5]=y&0xffffffff
            m=DivisionMachine({0:(4<<21)|(5<<16)|fn},0,r);m.step()
            self.assertEqual((m.lo,m.hi),(q&0xffffffff,rem&0xffffffff))

@unittest.skipUnless(BOOT.is_file() and MAP.is_file(),'private originals unavailable')
class DisplayComponentsTests(unittest.TestCase):
    def test_gauge_and_queue(self):
        r=results();self.assertEqual(len(r['gauge']),6);self.assertEqual(len(r['queue']),4)
        self.assertEqual((r['gauge'][0]['initial_gauge_steps'],r['gauge'][0]['animation_steps']),(8,2))
    def test_zero_maximum_is_unsafe(self):
        with self.assertRaises(ZeroDivisionError):gauge(load_code(),0,0,-1)

if __name__=='__main__':unittest.main()
