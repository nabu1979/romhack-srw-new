# SPDX-License-Identifier: MIT
"""Native70 FF0B scenario-select/read frontier, not actual disk I/O.

Original BOOT instructions execute to next VM boundary. Only sync read and
LZ decoder are replaced by explicit synthetic return/table-writing callbacks.
Original versus frozen v002 call lists are compared, not wall-clock latency.
"""
import json
import unittest
from pathlib import Path
from native_mips import words
from verify_battle_guard import create, DISPATCH
import skip_single_press_v2 as v

ROOT=Path(__file__).resolve().parent.parent
BOOT=ROOT/'private/inputs/main/identity/BOOT.bin'
MAP=ROOT/'private/research/battle/main_MAP.decompressed'
READ,DECODE=0x80032A8C,0x800DC570
CORE_SHA='6cd7c08ed4fde37418a54ae54be40260d7cbb6aeae3bde3b84529dcbd88b9031'


def run_case(boot, mp, same_scenario, patched):
    if v.sha(boot)!=v.ORIGINAL_SHA:raise ValueError('Unknown BOOT')
    if v.sha(mp)!='32efe62514e7f78bd99c54489b6818c5bb349445f56fa9a4d74fbd3802beeeab':raise ValueError('Unknown MAP')
    m=create(boot[2048:],mp,0x70,0x8007402E)
    core,a=v.generate()
    if v.sha(core)!=CORE_SHA:raise ValueError('Not frozen v002')
    if patched:
        m.code.update(words(core,v.ENTRY))
        for name,(address,pre)in v.HOOKS.items():
            assert (m.code[address],m.code[address+4])==pre
            m.code[address]=(2<<26)|((a.labels[name]>>2)&0x3ffffff);m.code[address+4]=0
    for address in range(v.STATE,v.STATE_END):m.memory[address]=0
    for off,value in [(v.GEN,7),(v.REQUEST_GEN,7),(v.VALID,1),(v.STAGE,3),
                      (v.KIND,v.COUNTER),(v.CAP_DEPTH,2),(v.ANCHOR_DEPTH,3)]:m.put(v.STATE+off,value)
    for i in range(3):m.put(v.STATE+v.PREFIX+i*4,m.get(v.STACK+i*4))
    m.put(v.OVERLAY,1)
    root=0x80160000;m.put(0x8007253C,root);m.put(root+0x110,0)
    # Synthetic index3 selects bounded source offset2400,size120. No assets.
    m.put(root+0x110+3*4,0x2400);m.put(root+0x110+4*4,0x2520)
    m.put(0x800FEC0F,3,1);m.put(0x8010174D,3 if same_scenario else 2,1)
    m.put(0x80101758,0x801E0000);m.put(0x801E002C,0x400)
    initial_depth=m.get(v.DEPTH);calls=[]
    for _ in range(3000):
        if m.pc in (READ,DECODE):
            assert m.pending_load is None
            args=m.r[4:8]
            calls.append({'entry':hex(m.pc),'arguments_a0_a3':[hex(x)for x in args]})
            if m.pc==READ:
                assert args==[11,0x801D0000,0x2400,0x120]
                m.r[2]=0x801D0000  # synthetic adjusted destination, NOT count
            else:
                assert args[:2]==[0x801D0000,0x801E0000]
                # Explicit decode substitute: install only table entry needed
                # by caller; do not decode/read/game-data-copy anything.
                m.put(0x801E002C,0x400);m.r[2]=0x600
            m.pc=m.r[31];m.next_pc=m.pc+4
        else:m.step()
        if m.pc==DISPATCH and m.get(v.OPCODE)==0x70 and m.get(v.IP)==0x80074031:break
    else:raise AssertionError('Boundary budget')
    assert m.get(v.DEPTH)==initial_depth
    assert m.get(0x80101754)==0x801E0400
    assert m.get(0x8010174D,1)==3
    assert m.get(v.STATE+v.VALID)==1
    assert not m.load_hazards
    assert 0x800C61DC not in m.executed  # native VM-child-call tail absent
    return {'same_scenario':same_scenario,'patched_v002':patched,'calls':calls,
            'read_wrapper_calls':sum(c['entry']==hex(READ)for c in calls),
            'decoder_calls':sum(c['entry']==hex(DECODE)for c in calls),
            'native_instructions_excluding_stubs':len(m.executed),
            'next_opcode':'0x70','next_operand_ip':'0x80074031',
            'depth_before':initial_depth,'depth_after':m.get(v.DEPTH),
            'selected_script':'0x801e0400','receipt_valid':bool(m.get(v.STATE+v.VALID)),
            'load_hazards':m.load_hazards}


@unittest.skipUnless(BOOT.is_file()and MAP.is_file(),'private originals unavailable')
class PreludeIOTests(unittest.TestCase):
    def test_same_and_different_scenario_original_v002_call_lists(self):
        for same in (True,False):
            with self.subTest(same_scenario=same):
                original=run_case(BOOT.read_bytes(),MAP.read_bytes(),same,False)
                patched=run_case(BOOT.read_bytes(),MAP.read_bytes(),same,True)
                self.assertEqual(original['calls'],patched['calls'])
                self.assertEqual(patched['read_wrapper_calls'],0 if same else 1)
                self.assertEqual(patched['decoder_calls'],0 if same else 1)

if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--report',action='store_true');args=p.parse_args()
    if args.report:print(json.dumps([run_case(BOOT.read_bytes(),MAP.read_bytes(),same,patched)for same in(True,False)for patched in(False,True)],indent=2))
    else:unittest.main(argv=['test_skip_prelude_io'])
