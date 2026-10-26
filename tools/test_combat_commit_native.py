# SPDX-License-Identifier: MIT
"""Actual original3D00 ordinary non-kill commit on synthetic result/unit state.
No emulator, assets output, renderer, damage calculation or game execution.
"""
import unittest
from pathlib import Path
from native_mips import Machine,words
from resident_loader import ORIGINAL_SHA,sha

ROOT=Path(__file__).resolve().parent.parent
BOOT=ROOT/'private/inputs/main/identity/BOOT.bin'
MAP=ROOT/'private/research/battle/main_MAP.decompressed'
ENTRY,RETURN,RECORD,UNITS=0x80141FB4,0x81234560,0x800FDD00,0x801A0000
ROLE_IDS=(2,5)
MASK=0x3FFFE000


def run_commit(boot,mp,records,hp=(1000,1200),repeat=1,initialize_only=False):
    assert sha(boot)==ORIGINAL_SHA
    assert sha(mp)=='32efe62514e7f78bd99c54489b6818c5bb349445f56fa9a4d74fbd3802beeeab'
    code=words(boot[2048:],0x80030000);code.update(words(mp,0x80116370))
    regs=[0x12340000+i for i in range(32)];regs[0]=0;regs[29]=0x801FF000;regs[31]=RETURN
    m=Machine(code,ENTRY,regs)
    m.memory.update({0x80030000+i:x for i,x in enumerate(boot[2048:])})
    m.memory.update({0x80116370+i:x for i,x in enumerate(mp)})
    for address in range(UNITS,UNITS+0x1000):m.memory[address]=0
    m.put(0x801028B4,UNITS)
    for role,unit in enumerate(ROLE_IDS):
        m.put(0x80116188+role,unit,1);m.put(0x80100E30+role,role,1)
        m.put(UNITS+unit*0x144,0x80000003|(hp[role]<<13))
        m.put(UNITS+unit*0x144+9,80,1)
        m.put(UNITS+unit*0x144+0x28+role*16,12,1)
    for i in range(4):
        for offset in range(40):m.put(RECORD+i*40+offset,0,1)
    for i,row in enumerate(records):
        flags,damage,self_damage,en,ammo=row
        m.put(RECORD+i*40,flags);m.put(RECORD+i*40+4,self_damage)
        m.put(RECORD+i*40+8,damage);m.put(RECORD+i*40+0x22,en,1);m.put(RECORD+i*40+0x23,ammo,1)
    if initialize_only:return m,[]
    snapshots=[]
    for _ in range(repeat):
        m.pc=ENTRY;m.next_pc=m.pc+4;m.r[31]=RETURN
        start=len(m.executed)
        for _ in range(4000):
            if m.pc==RETURN:break
            m.step()
        else:raise AssertionError('commit budget')
        assert m.r[2]==0x6001
        assert all(m.r[r]==regs[r]for r in list(range(16,24))+[28,29,30,31])
        assert not m.load_hazards
        # Selected fixtures do not invoke any nested helper: actual3D00 entire
        # body executes without stubs; fail if fixture leaves that body.
        assert all(ENTRY<=pc<0x801424B8 for pc in m.executed[start:])
        snapshots.append({'hp':[(m.get(UNITS+u*0x144)>>13)&0x1ffff for u in ROLE_IDS],
                          'en':[m.get(UNITS+u*0x144+9,1)for u in ROLE_IDS],
                          'ammo':[m.get(UNITS+u*0x144+0x28+r*16,1)for r,u in enumerate(ROLE_IDS)],
                          'instructions':len(m.executed)-start})
    return m,snapshots


@unittest.skipUnless(BOOT.is_file()and MAP.is_file(),'private originals unavailable')
class CombatCommitTests(unittest.TestCase):
    def run_records(self,rows,**kw):return run_commit(BOOT.read_bytes(),MAP.read_bytes(),rows,**kw)
    def test_one_record_target_not_actor_and_costs(self):
        m,r=self.run_records([(0x40000,230,0,7,1)])
        self.assertEqual(r[0]['hp'],[1000,970]);self.assertEqual(r[0]['en'],[73,80]);self.assertEqual(r[0]['ammo'],[11,12])
        for unit in ROLE_IDS:self.assertEqual(m.get(UNITS+unit*0x144)&~MASK,0x80000003)
    def test_counter_role_and_multiple_records_are_not_index_parity(self):
        # bit16..17==1 keeps actor0; ordinary second row advances to actor1.
        _,r=self.run_records([(0x10000,50,0,7,1),(0,70,0,7,1),(0x40000,100,0,9,2)])
        self.assertEqual(r[0]['hp'],[900,1080])
        self.assertEqual(r[0]['en'],[73,71]);self.assertEqual(r[0]['ammo'],[11,10])
    def test_miss_zero_damage_still_follows_native_cost_path(self):
        _,r=self.run_records([(0x40000,0,0,7,1)])
        self.assertEqual(r[0]['hp'],[1000,1200]);self.assertEqual(r[0]['en'],[73,80])
    def test_mode4_self_damage_is_additional_separate_field(self):
        _,r=self.run_records([(0x40004,90,40,0,0)])
        self.assertEqual(r[0]['hp'],[960,1110])
    def test_native_commit_is_not_idempotent_do_not_call_for_display(self):
        _,r=self.run_records([(0x40000,230,0,7,1)],repeat=2)
        self.assertEqual(r[0]['hp'],[1000,970]);self.assertEqual(r[1]['hp'],[1000,740])
        self.assertEqual(r[1]['en'],[66,80]);self.assertEqual(r[1]['ammo'],[10,12])
    def test_native_postcalculate_clamps_lethal_damage_without_hp_commit(self):
        m,_=self.run_records([(0,1600,0,7,1),(0,50,0,7,1)],initialize_only=True)
        for u in ROLE_IDS:m.put(0x80100E48+u*32,0)
        before=[m.get(UNITS+u*0x144)for u in ROLE_IDS]
        m.pc=0x80141A34;m.next_pc=m.pc+4
        start=len(m.writes)
        for _ in range(3000):
            if m.pc==RETURN:break
            m.step()
        else:self.fail('native postcalculate budget')
        self.assertEqual([m.get(UNITS+u*0x144)for u in ROLE_IDS],before)
        self.assertEqual(m.get(RECORD+8),1200)
        self.assertEqual(m.get(RECORD)&0x40400,0x40400)  # kill + stop
        self.assertTrue(all(RECORD<=addr<RECORD+160 or 0x801FEFF8<=addr<0x801FF000
                            for addr,size,value in m.writes[start:]))
        self.assertFalse(m.load_hazards)
        # Follow originalcommit into killing helper, then its native HP-clear
        # prefix only. Remaining morale/pilot/event helper effects NOT tested.
        m.pc=ENTRY;m.next_pc=m.pc+4;m.r[31]=RETURN
        for _ in range(3000):
            if m.pc==0x801424B8:break
            m.step()
        else:self.fail('native kill helper not reached')
        self.assertEqual(m.r[4:7],[0,0,1])  # recordindex, actorrole, targetrole
        for _ in range(100):
            if m.pc==0x8014250C:break
            m.step()
        else:self.fail('native kill clear prefix')
        self.assertEqual((m.get(UNITS+ROLE_IDS[1]*0x144)>>13)&0x1ffff,0)
        self.assertEqual(m.get(UNITS+ROLE_IDS[1]*0x144)&~MASK,0x80000003)
        self.assertFalse(m.load_hazards)

    def test_vm_pending_return0_then_original_commit_once(self):
        # Model-only pending placeholder, NOT an implemented display hook.
        # Original primary3D and VM interpreter run both frames.
        m,_=self.run_records([(0x40000,230,0,7,1)],initialize_only=True)
        ip,op=0x800FDC48,0x800FDC4C
        m.put(ip,0x8011779D);m.put(op,0x3D);m.put(0x800FDCFC,0)
        original=m.code[ENTRY],m.code[ENTRY+4]
        m.code[ENTRY]=0x03E00008;m.code[ENTRY+4]=0x34020000  # jrra;v0=0
        m.pc=0x800B6E90;m.next_pc=m.pc+4;m.r[31]=RETURN
        for _ in range(1000):
            if m.pc==RETURN:break
            m.step()
        else:self.fail('pending frame')
        self.assertEqual(m.get(ip),0x8011779D);self.assertEqual(m.get(op),0x3D)
        self.assertEqual((m.get(UNITS+ROLE_IDS[1]*0x144)>>13)&0x1ffff,1200)
        m.code[ENTRY],m.code[ENTRY+4]=original
        m.pc=0x800B6E90;m.next_pc=m.pc+4;m.r[31]=RETURN
        starts=0
        for _ in range(4000):
            if m.pc==0x800B6E98 and m.get(op)==0x8B and m.get(ip)==0x8011779F:break
            if m.pc==ENTRY:starts+=1
            m.step()
        else:self.fail('native commit nextopcode')
        self.assertEqual(starts,1)
        self.assertEqual((m.get(UNITS+ROLE_IDS[1]*0x144)>>13)&0x1ffff,970)
        self.assertFalse(m.load_hazards)

    def test_four_record_chain_roles_and_stop(self):
        _,r=self.run_records([(0x10000,10,0,9,2),(0,20,0,4,1),(0x10000,30,0,8,2),(0x40000,40,0,5,1)])
        self.assertEqual(r[0]['hp'],[930,1170]);self.assertEqual(r[0]['en'],[76,75]);self.assertEqual(r[0]['ammo'],[11,11])

if __name__=='__main__':unittest.main()
