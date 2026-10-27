# SPDX-License-Identifier: MIT
"""Unintegrated native plan/reference differential; no renderer/game execution."""
import itertools,unittest,struct
from native_mips import Machine,words
from skip_result_plan import ENTRY,MAGIC,generate,reference
INP,OUT,STOP=0x80260000,0x80260100,0x81234560

def run(snapshot,magic=MAGIC):
    count,hps,maxima,ids,records=snapshot
    code,_=generate();r=[0x12340000+i for i in range(32)];r[0]=0;r[4]=INP;r[5]=OUT;r[31]=STOP
    m=Machine(words(code,ENTRY),ENTRY,r)
    for addr in range(INP,OUT+64):m.put(addr,0,1)
    for i,v in enumerate([magic,count,*hps,*maxima,*ids]):m.put(INP+i*4,v)
    for i,(flags,damage)in enumerate(records):m.put(INP+32+40*i,flags);m.put(INP+40+40*i,damage)
    before=bytes(m.get(INP+i,1)for i in range(192))
    for _ in range(1000):
        if m.pc==STOP:break
        m.step()
    else:raise AssertionError('budget')
    assert before==bytes(m.get(INP+i,1)for i in range(192))
    assert all(OUT<=addr<OUT+40 for addr,n,v in m.writes)
    assert all(m.r[i]==r[i]for i in range(16,32))
    assert not m.load_hazards
    out=None
    if m.r[2]:
        assert m.get(OUT)==1
        out=[tuple(m.get(OUT+8+16*i+4*j)for j in range(4))for i in range(m.get(OUT+4))]
    else:assert m.get(OUT)==m.get(OUT+4)==0
    return out

class PlanTests(unittest.TestCase):
    def test_relocation_preserves_leaf_words_and_rejects_bad_layout(self):
        default,_=generate();relocated,a=generate(base=0x80206000)
        self.assertEqual(len(default),len(relocated))
        for old,new in zip(struct.unpack('<'+'I'*(len(default)//4),default),struct.unpack('<'+'I'*(len(relocated)//4),relocated)):
            if old>>26 in (2,3):
                self.assertEqual(((old&0x3ffffff)<<2)-ENTRY,((new&0x3ffffff)<<2)-0x80206000)
            else:self.assertEqual(old,new)
        self.assertEqual(a.base,0x80206000)
        for base in (0x80100000,0x80200001,0x807ffffc):
            with self.assertRaises(ValueError):generate(base=base)

    def test_weapon_selector_one_preserved_and_two_three_rejected(self):
        for count in (1,2):
            for selector in range(4):
                records=[(0x40c70|(selector<<12),1200)] if count==1 else [(0x870|(selector<<12),100),(0x240870|(selector<<12),50)]
                snapshot=(count,(1000,1200),(1500,1500),(2,5),records)
                result=run(snapshot)
                self.assertEqual(result,reference(snapshot))
                if selector<2:
                    plain=(count,snapshot[1],snapshot[2],snapshot[3],[(f&~0x3000,d)for f,d in records])
                    self.assertEqual(result,run(plain));self.assertIsNotNone(result)
                else:self.assertIsNone(result)
        # Actual producer-shaped prior lethal flags: same HP plan, no flag edits.
        for flag in (0x40c70,0x41c70):
            self.assertEqual(run((1,(2974,557),(4800,1000),(7,5),[(flag,557)])),[(5,557,557,3)])

    def test_native_commit_weapon_selector_zero_one_equivalence(self):
        from test_combat_commit_native import BOOT,MAP,run_commit,RECORD,UNITS
        if not BOOT.is_file()or not MAP.is_file():self.skipTest('private originals unavailable')
        b,p=BOOT.read_bytes(),MAP.read_bytes()
        # Native non-helper commit fixtures: verify costs/HP and exact control flow.
        # This is not a full lethal/morale-helper or damage-calculation claim.
        for rows in [[(0x40070,0,0,7,1)],[(0x70,100,0,7,1),(0x40070,50,0,9,2)]]:
            pair=[]
            for selector in (0,1):
                records=[(f|(selector<<12),*rest)for f,*rest in rows]
                m,result=run_commit(b,p,records)
                self.assertEqual([m.get(RECORD+i*40)for i in range(len(rows))],[r[0]for r in records])
                pair.append((result,bytes(m.get(UNITS+i,1)for i in range(0x1000)),m.executed))
            self.assertEqual(pair[0],pair[1])

    def test_native_reference_matrix(self):
        for count in (1,2):
            for flags,damage in itertools.product((0x70,0x870,0xc70,0x200870,0x200c70,0x10000,1,0x200,0x1000),(0,50,1200,1201,0xffffffff)):
                records=[(flags|(0x40000 if count==1 else 0),damage)]
                if count==2:records.append((0x40870,100))
                snapshot=(count,(1000,1200),(1500,1500),(2,5),records)
                with self.subTest(count=count,flags=flags,damage=damage):self.assertEqual(run(snapshot),reference(snapshot))
    def test_lethal_counter_and_miss_zero_distinct(self):
        cases=[(1,(1000,1200),(1500,1500),(2,5),[(0x40c70,1200)]),
               (2,(1000,1200),(1500,1500),(2,5),[(0x70,0),(0x40c70,1000)]),
               (2,(1000,1200),(1500,1500),(2,5),[(0x870,0),(0x40070,0)])]
        for s in cases:self.assertEqual(run(s),reference(s))
        self.assertEqual([r[3]for r in run(cases[-1])],[1,2])
    def test_selected_effect_fields_zero_through_six_are_not_ordinary_none(self):
        for field in range(7):
            snapshot=(1,(1000,1200),(1500,1500),(2,5),[(0x40800|(field<<4),30)])
            self.assertIsNone(reference(snapshot));self.assertIsNone(run(snapshot))
        snapshot=(1,(1000,1200),(1500,1500),(2,5),[(0x40870,30)])
        self.assertIsNotNone(run(snapshot))

    def test_invalid_snapshot_before_publication(self):
        base=(1,(1000,1200),(1500,1500),(2,5),[(0x40870,30)])
        for field,value in [(0,0),(0,3),(1,(0,1200)),(2,(999,1500)),(2,(0x20000,1500)),(3,(2,2)),(3,(2,256)),(4,[(0x800,30)])]:
            s=list(base);s[field]=value;self.assertIsNone(run(s))
        self.assertIsNone(run(base,magic=0))
    def test_late_rejection_never_publishes_partial_plan(self):
        s=(2,(1000,1200),(1500,1500),(2,5),[(0x200870,100),(0x40871,0)])
        self.assertIsNone(run(s))
    def test_native_producer_and_postcalculate_bit21(self):
        from test_combat_commit_native import BOOT,MAP,run_commit,RETURN,RECORD,ROLE_IDS
        if not BOOT.is_file() or not MAP.is_file():self.skipTest('private originals unavailable')
        b,p=BOOT.read_bytes(),MAP.read_bytes()
        for status in (0,1):
            flags=[]
            for role in (0,1):
                m,_=run_commit(b,p,[(0x870,100,0,0,0),(0x40870,100,0,0,0)],initialize_only=True)
                m.put(0x80100e44+ROLE_IDS[1]*32,status<<19)
                m.r[4]=role;m.r[5]=role;m.pc=0x801408c4;m.next_pc=m.pc+4
                for _ in range(100):
                    if m.pc==0x80140978:break
                    m.step()
                else:self.fail('producer prefix')
                f=m.get(RECORD+role*40);flags.append(f)
                self.assertEqual(bool(f&0x200000),(role==0) if status==0 else(role==1))
                self.assertFalse(m.load_hazards)
            m,_=run_commit(b,p,[(flags[0],100,0,0,0),(flags[1],100,0,0,0)],initialize_only=True)
            for u in ROLE_IDS:m.put(0x80100e48+u*32,0)
            m.pc=0x80141a34;m.next_pc=m.pc+4
            for _ in range(1000):
                if m.pc==RETURN:break
                m.step()
            else:self.fail('postcalculate')
            self.assertEqual([m.get(RECORD+i*40)for i in(0,1)],flags)
            self.assertFalse(m.load_hazards)
            s=(2,(1000,1200),(1500,1500),ROLE_IDS,list(zip(flags,(100,100))))
            self.assertEqual(run(s),reference(s));self.assertIsNotNone(run(s))
if __name__=='__main__':unittest.main()
