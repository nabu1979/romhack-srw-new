# SPDX-License-Identifier: MIT
"""Original VM return-to-commit paths with synthetic unit/UI state, no display.
Stops before original3D00; no production hooks or resultcommit modifications.
"""
import unittest
from test_combat_commit_native import BOOT,MAP,run_commit,UNITS,ROLE_IDS,RECORD
from skip_core import IP,OPCODE,DEPTH,STACK
DISPATCH,FRAME,RETURN=0x800B6E98,0x800B6E90,0x81234560

def route(which,decision=0,child=False):
    m,_=run_commit(BOOT.read_bytes(),MAP.read_bytes(),[(0x40000,230,0,7,1)],initialize_only=True)
    m.put(OPCODE,8);m.put(IP,0x80074049);m.put(0x800FDCFC,0)
    if which=='counter':
        m.put(DEPTH,2);m.put(STACK,0x80116000);m.put(STACK+4,0x80116F99)
    else:
        m.put(DEPTH,3);m.put(STACK,0x801165A2 if which=='player_171CD'else 0x80116000)
        m.put(STACK+4,0x801171CD if which=='player_171CD'else 0x801165B3);m.put(STACK+8,0x80117340)
    m.put(0x80116190,2,2);m.put(0x801571B4,5,2);m.put(0x80156D70,decision,1)
    m.put(0x801598C8,0x801B0000)
    for address in range(0x801B0000,0x801B1000):m.memory[address]=0xff
    for u in ROLE_IDS:
        m.put(0x80100E3C+u*32,1,1);m.put(0x80100E3D+u*32,1,1)
    m.put(0x800FECA0,0)
    m.put(0x8007808C,1);m.put(0x800FED56,0,1);m.put(0x800814E2+28,0xFF00 if not child else 0,2)
    m.put(0x800FED61,m.get(0x800FED61,1)&~2,1)  # flag14 false: nativecommit admitted
    snapshot=lambda:(bytes(m.get(RECORD+i,1)for i in range(160)),tuple(m.get(UNITS+u*0x144)for u in ROLE_IDS),bytes(m.get(0x80116188+i,1)for i in range(2)))
    before=snapshot();m.pc=FRAME;m.next_pc=m.pc+4;m.r[31]=RETURN
    frames=0;boundaries=[];first=len(m.writes)
    for _ in range(12000):
        if m.pc==RETURN:
            frames+=1
            if frames>20:raise AssertionError('frame budget')
            m.pc=FRAME;m.next_pc=m.pc+4;m.r[31]=RETURN
        if m.pc==DISPATCH:
            point=(m.get(OPCODE),m.get(IP))
            boundaries.append(point)
            if point==(0x3D,0x8011779D):break
            if child and point==(0x0F,0x8007420A):break
        m.step()
    else:raise AssertionError('instruction budget')
    assert snapshot()==before
    assert not m.load_hazards
    return m,{'route':which,'decision':decision,'counter_child':child,'frames':frames,
              'boundaries':[[hex(x),hex(y)]for x,y in boundaries],
              'write_addresses':sorted(set(hex(a)for a,n,v in m.writes[first:])),
              'protected_records_HP_participants_unchanged':True,'instructions':len(m.executed)}

def counter_child_frontier():
    # Explicit valid no-active-voice fixture; native read setup runs, but stop
    # at BIOS A0 before any actual I/O/emulation. Not entire child closure.
    m,summary=route('counter',child=True);m.r[28]=0x80072528
    m.put(0x80115EEC,0x80190000)
    for i in range(32):m.put(0x80081C22+i*28,0xFFFF,2)
    protected=lambda:(bytes(m.get(RECORD+i,1)for i in range(160)),tuple(m.get(UNITS+u*0x144)for u in ROLE_IDS),bytes(m.get(0x80116188+i,1)for i in range(2)))
    before=protected();calls=[];frames=0;boundaries=[]
    for _ in range(12000):
        if m.pc==0xA0:break
        if m.pc==RETURN:
            frames+=1;m.pc=FRAME;m.next_pc=m.pc+4;m.r[31]=RETURN
        if m.pc==DISPATCH:boundaries.append([hex(m.get(OPCODE)),hex(m.get(IP))])
        if m.pc in(0x80032B00,0x80032C08):calls.append({'entry':hex(m.pc),'args':[hex(v)for v in m.r[4:8]]})
        m.step()
    else:raise AssertionError('child I/O frontier budget')
    assert protected()==before and not m.load_hazards
    assert calls[0]['args']==['0xc','0x80190000','0x0','0x52cb']
    return {'stop':'BIOS A0 entry before execution','frames':frames,'calls':calls,
            'boundaries':boundaries,'protected_records_HP_participants_unchanged':True,
            'limits':'Syntheticemptyvoices; not BIOS/CD/dataread/completion/audiohelper closure.'}

@unittest.skipUnless(BOOT.is_file()and MAP.is_file(),'private originals unavailable')
class PostReturnTests(unittest.TestCase):
    def test_counter_child_native_async_read_frontier(self):
        r=counter_child_frontier();self.assertEqual(r['stop'],'BIOS A0 entry before execution')
    def test_player165B3_reaches_same_original_commit(self):
        m,r=route('player_165B3');self.assertEqual((m.get(OPCODE),m.get(IP)),(0x3D,0x8011779D))
    def test_player171CD_all_five_native_decisions_reach_same_commit(self):
        for choice in range(5):
            with self.subTest(choice=choice):
                m,r=route('player_171CD',choice);self.assertEqual((m.get(OPCODE),m.get(IP)),(0x3D,0x8011779D))
    def test_counter_no_child_and_actual_conditional_child_ingress(self):
        m,r=route('counter');self.assertEqual((m.get(OPCODE),m.get(IP)),(0x3D,0x8011779D))
        m,r=route('counter',child=True);self.assertEqual((m.get(OPCODE),m.get(IP)),(0x0F,0x8007420A))

if __name__=='__main__':unittest.main()
