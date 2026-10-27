# SPDX-License-Identifier: MIT
import unittest,struct,hashlib
from pathlib import Path
from native_mips import Machine,words
from skip_live_snapshot import *
from skip_result_plan import generate as plan_generate,ENTRY as PLAN_ENTRY
BASE=0x80580000;DEST=0x80581000;STOP=0x81234560
ROOT=Path(__file__).resolve().parents[1];BOOT=ROOT/'private/inputs/main/identity/BOOT.bin'

def fixture(ids=(3,71),hp=(1000,2000),maxparts=((1900,100),(2000,200)),flags=(0x870,0x40870)):
    blob,_=generate(BASE,DEST);regs=[i*0x10203 for i in range(32)];regs[0]=0;regs[31]=STOP
    m=Machine(words(blob,BASE),BASE,regs)
    m.put(0x801028b4,UNIT_BASE);m.put(0x80116188,ids[0],1);m.put(0x80116189,ids[1],1)
    for role,idx in enumerate(ids):
        m.put(MAP_BASE+idx*32,10,1);m.put(MAP_BASE+idx*32+8,0);m.put(MAP_BASE+idx*32+12,0)
        m.put(UNIT_BASE+idx*0x144,hp[role]<<13)
        lo,bonus=maxparts[role];m.put(UNIT_BASE+idx*0x144+4,lo|(bonus<<17))
    for i,flag in enumerate(flags):
        for off in range(0,40,4):m.put(RESULT+i*40+off,0x12340000+off+i)
        m.put(RESULT+i*40,flag);m.put(RESULT+i*40+8,123 if flag&0x800 else 0)
    for off in range(112):m.put(DEST+off,0xa5,1)
    return m

def run(m):
    before=dict(m.memory);regs=m.r.copy();m.writes=[]
    for _ in range(1500):
        if m.pc==STOP:break
        m.step()
    else:raise AssertionError('budget')
    assert not m.load_hazards
    assert all(DEST<=p<p+n<=DEST+112 for p,n,v in m.writes)
    assert all(m.memory.get(p)==v for p,v in before.items()if not DEST<=p<DEST+112)
    assert all(m.r[i]==regs[i]for i in [*range(16,24),28,29,30,31])
    return m.r[2]

class SnapshotTests(unittest.TestCase):
    def test_one_two_records_and_native_plan_input(self):
        for flags in [(0x40870,0xdeadbeef),(0x870,0x40870),(0x70,0x40870)]:
            m=fixture(flags=flags);self.assertEqual(run(m),1)
            header=[m.get(DEST+i*4)for i in range(8)]
            self.assertEqual(header,[MAGIC,1 if flags[0]&0x40000 else 2,1000,2000,2000,2200,3,71])
            count=header[1]
            self.assertEqual(bytes(m.get(DEST+32+i,1)for i in range(40*count)),bytes(m.get(RESULT+i,1)for i in range(40*count)))
            if count==1:self.assertEqual(bytes(m.get(DEST+72+i,1)for i in range(40)),bytes(40))
            self.assertEqual(m.writes[-1],(DEST,4,MAGIC))
            pb,_=plan_generate();m.code.update(words(pb,PLAN_ENTRY));m.pc=PLAN_ENTRY;m.next_pc=m.pc+4
            m.r[4]=DEST;m.r[5]=DEST+0x100;m.r[31]=STOP
            for _ in range(1500):
                if m.pc==STOP:break
                m.step()
            self.assertEqual(m.r[2],1)
    def test_rejections_and_no_original_writes(self):
        edits=[(0x801028b4,0x801e5000,4),(0x80116189,72,1),(0x80116189,255,1),(0x80116189,3,1),
               (MAP_BASE+3*32,255,1),(MAP_BASE+3*32+8,0x800000,4),(MAP_BASE+3*32+11,1,1),(MAP_BASE+71*32+12,0x200000,4),
               (UNIT_BASE+3*0x144,0,4),(UNIT_BASE+3*0x144+4,1,4),
               (UNIT_BASE+3*0x144+4,0xffffffff,4),(RESULT,0x10000,4),(RESULT+40,0x800,4)]
        for p,v,n in edits:
            m=fixture();m.put(p,v,n);self.assertEqual(run(m),0,(hex(p),hex(v)))
            self.assertEqual(m.get(DEST),0);self.assertEqual(m.get(DEST+4),0)
    def test_effect_selector_is_exactly_none_sentinel_for_each_record(self):
        for idx in (0,1):
            for field in range(7):
                m=fixture();flag=m.get(RESULT+idx*40)
                m.put(RESULT+idx*40,(flag&~0x70)|(field<<4))
                self.assertEqual(run(m),0)

    def test_weapon_selector_zero_one_copy_and_two_three_reject_each_record(self):
        for idx in (0,1):
            for selector in range(4):
                m=fixture();flags=m.get(RESULT+idx*40)|(selector<<12)
                m.put(RESULT+idx*40,flags)
                self.assertEqual(run(m),int(selector<2))
                self.assertEqual(m.get(RESULT+idx*40),flags)
                if selector<2:self.assertEqual(m.get(DEST+32+idx*40),flags)
                else:self.assertEqual(m.get(DEST),0)

    def test_bounds(self):
        for b,d in [(BASE,BASE+4),(BASE,0x80180000),(0x807ffffc,DEST),(BASE,DEST+1)]:
            with self.assertRaises(ValueError):generate(b,d)
    @unittest.skipUnless(BOOT.is_file(),'private original unavailable')
    def test_exact_native_hp_branch_matches_snapshot(self):
        b=BOOT.read_bytes();self.assertEqual(hashlib.sha256(b).hexdigest(),'72062905696ec39575ed3593f3d3a93f6fc330263d7f1328afb76e737ac05a50')
        for current,lo,bonus in [(1,1,0),(1000,1900,100),(131071,131071,0),(80000,70000,30000)]:
            m=fixture(hp=(current,2000),maxparts=((lo,bonus),(2000,200)));self.assertEqual(run(m),1)
            expected=(m.get(DEST+8),m.get(DEST+16));m.code.update(words(b[2048:],0x80030000))
            m.pc=0x800f4a44;m.next_pc=m.pc+4;m.r[4]=3
            for _ in range(100):
                if m.pc==0x800f4ac4:break
                m.step()
            self.assertEqual((m.r[8],m.r[7]),expected);self.assertFalse(m.load_hazards)

if __name__=='__main__':unittest.main()
