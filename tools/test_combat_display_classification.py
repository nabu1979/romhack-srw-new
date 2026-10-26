# SPDX-License-Identifier: MIT
"""Bounded actual probability/record branches, not full combat outcome labels."""
import unittest
from test_map_display_components import BOOT,MAP,load_code,Machine,run,STOP


def probability_endpoints(code):
    rows=[]
    for chance in (0,100):
        r=[0]*32;r[4]=0;r[5]=chance;r[29]=0x801FF000;r[31]=STOP
        m=Machine(code,0x80133A98,r);run(m)
        assert m.r[2]==int(chance==100)
        assert 0x80056B74 not in m.executed
        assert not m.load_hazards
        rows.append({'chance':chance,'accepted':m.r[2]})
    return rows


def accepted_bit_branch(code,accepted):
    r=[0]*32;r[2]=accepted;r[16]=0;r[18]=1;r[19]=0
    m=Machine(code,0x80140EE4,r)
    m.put(0x80116188,2,1);m.put(0x80116189,3,1)
    m.put(0x80100E30,0,1);m.put(0x800FDD00,0)
    stop=0x80140F34 if accepted else 0x80141138
    for _ in range(100):
        if m.pc==stop:break
        m.step()
    else:raise AssertionError('branch stop')
    assert m.get(0x800FDD00)==(0x800 if accepted else 0)
    assert not m.load_hazards
    return {'probability_result':accepted,'record_flags':hex(m.get(0x800FDD00)),
            'stop':hex(stop),'damage_calculator_executed':False}


def normalization(code,mode,damage):
    r=[0]*32;r[2]=0;r[19]=0
    m=Machine(code,0x80141650,r)
    m.put(0x800FDD00,0x800|mode);m.put(0x800FDD08,damage)
    for _ in range(200):
        if m.pc==0x801416E8:break
        m.step()
    else:raise AssertionError('normalization stop')
    f=m.get(0x800FDD00);d=m.get(0x800FDD08)
    assert bool(f&0x800)==(mode not in (1,2,3,4))
    assert d==(0 if mode in (1,2,3,4,10) else (10 if 1<=damage<=9 else damage))
    assert all(a in (0x800FDD00,0x800FDD08)for a,n,v in m.writes)
    assert not m.load_hazards
    return {'mode':mode,'initial_damage':damage,'normalized_damage':d,
            'final_bit0800':bool(f&0x800),'instructions':len(m.executed)}


def results():
    c=load_code()
    return {'probability_endpoints':probability_endpoints(c),
            'record_gate':[accepted_bit_branch(c,x)for x in(0,1)],
            'normalization':[normalization(c,m,d)for m in(0,1,2,3,4,10,11)for d in(0,7,20)]}


@unittest.skipUnless(BOOT.is_file()and MAP.is_file(),'private originals unavailable')
class ClassificationTests(unittest.TestCase):
    def test_original_gate_and_special_zero_modes(self):
        r=results();self.assertEqual(len(r['normalization']),21)

if __name__=='__main__':unittest.main()
