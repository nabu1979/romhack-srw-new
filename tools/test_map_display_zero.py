# SPDX-License-Identifier: MIT
"""Existing numeric glyph path accepts zero; not a rendered zero/miss UI test."""
import unittest
from test_map_display_components import BOOT,MAP,DivisionMachine,load_code,run,STOP


class NumericMachine(DivisionMachine):
    def step(self):
        w=self.code[self.pc]
        if w>>26==0 and w&63==25:
            assert self.pending_load is None
            value=self.r[(w>>21)&31]*self.r[(w>>16)&31]
            self.lo=value&0xffffffff;self.hi=(value>>32)&0xffffffff
            self.executed.append(self.pc)
            self.pc,self.next_pc=self.next_pc,self.next_pc+4
        else:super().step()

def numeric_case(amount,digit_count,counter):
    code=load_code();b=BOOT.read_bytes()[2048:]
    r=[0]*32;r[4]=0x801D0000;r[5]=0x801E0010;r[6]=0
    r[29]=0x801FF000;r[31]=STOP
    m=NumericMachine(code,0x800F4800,r)
    m.memory.update({0x80030000+i:x for i,x in enumerate(b)})
    for i in range(0x1000):m.memory[0x801FE000+i]=0
    m.put(0x801D0006,0,2)
    m.put(0x800FDC14,digit_count,1);m.put(0x800FDC18,amount)
    m.put(0x800FEB40,counter,2);m.put(0x801E0011,1,1)
    run(m)
    expected=ord(str(abs(amount))[digit_count-counter])+5
    assert m.get(0x801D0006,2)==expected
    assert m.get(0x800FEB96,2)==1
    assert 0x80056BA4 in m.executed  # real sprintf, no formatter substitute
    assert not m.load_hazards
    assert all(0x801FE000<=a<0x80200000 or a in (0x801D0006,0x800FEB96)
               for a,n,v in m.writes)
    return {'amount':amount,'digit_count':digit_count,'counter':counter,
            'glyph_index':m.get(0x801D0006,2),'instructions':len(m.executed),
            'real_native_sprintf':True,'load_delay_hazards':0}


def results():
    return [numeric_case(0,1,1)]+[numeric_case(-123,3,i)for i in (3,2,1)]


class NumericPrimitiveTests(unittest.TestCase):
    def test_multu_unsigned(self):
        r=[0]*32;r[4]=0xffffffff;r[5]=2
        m=NumericMachine({0:(4<<21)|(5<<16)|25},0,r);m.step()
        self.assertEqual((m.hi,m.lo),(1,0xfffffffe))


@unittest.skipUnless(BOOT.is_file() and MAP.is_file(),'private originals unavailable')
class MapZeroTests(unittest.TestCase):
    def test_original_zero_and_nonzero_glyphs(self):
        r=results()
        self.assertEqual([x['glyph_index'] for x in r],[0x35,0x36,0x37,0x38])

if __name__=='__main__':unittest.main()
