# SPDX-License-Identifier: MIT
"""Generated MIPS with explicit MOCK resource callbacks, not game/GPU proof."""
import unittest
from native_mips import Machine,words
from resident_loader import R
import postcommit_join_native as n
from postcommit_join_model import route_path,MINT_TAILS,COMMIT,TARGET
B,S,CAP,CHECK,RET,SP=0x80600000,0x80610000,0x80620000,0x80620010,0x81234560,0x801FF000
ROOT_FIELD=0x8007253C # Original script-table base, NOT sole VM-owner proof.
READY=S+256
RAW,A=n.generate(B,S,CAP,CHECK,root_field=ROOT_FIELD,ready_address=READY)
COND=0xA5A5A5A1
class NativeTokenTests(unittest.TestCase):
    def fixture(self,route='player_165B3',prefix=()):
        m=Machine(words(RAW,B),B)
        for i,b in enumerate(RAW):m.put(B+i,b,1)
        for i in range(n.SIZE):m.put(S+i,0,1)
        for i,b in enumerate(n.PREIMAGE):m.put(n.SCRIPT+i,b,1)
        m.put(READY,1)
        for off,v in ((n.old.GEN,7),(n.old.REQUEST_GEN,7),(n.old.VALID,1),(n.old.STAGE,3),(n.BRIDGE_REQUEST_SEQ,1),(n.old.KIND,n.old.COUNTER if route=='counter' else n.old.PLAYER)):
            m.put(n.old.STATE+off,v)
        stack=prefix+MINT_TAILS[route];m.put(n.old.STATE+n.old.ANCHOR_DEPTH,len(stack));m.put(n.old.STATE+n.old.CAP_DEPTH,len(stack)-1)
        for i,p in enumerate(stack):m.put(n.old.STATE+n.old.PREFIX+4*i,p)
        m.put(ROOT_FIELD,0x80073000);m.put(n.OVERLAY,1);m.put(n.CONDITION,COND)
        self.point(m,(0x93,0x80074046,MINT_TAILS[route]),prefix);return m
    def point(self,m,node,prefix=()):
        op,ip,tail=node;stack=prefix+tail;m.put(n.OPCODE,op);m.put(n.IP,ip);m.put(n.DEPTH,len(stack))
        for i,p in enumerate(stack):m.put(n.STACK+4*i,p)
    def call(self,m,name,capture=1,check=1,callback=None):
        regs=[0x12340000+i for i in range(32)];regs[0]=0;regs[29]=SP;regs[31]=RET;m.r=regs[:]
        m.hi,m.lo=0xABCDEF01,0x10203040
        m.pc=A.labels[name];m.next_pc=m.pc+4;m.writes=[];calls=[];oldcondition=m.get(n.CONDITION)
        for _ in range(25000):
            if m.pc==RET:break
            if m.pc in(CAP,CHECK):
                calls.append(m.pc);self.assertEqual(m.r[4],S)
                if callback:callback(m,m.pc)
                # Deliberately clobber every caller-saved register exceptRA.
                result=capture if m.pc==CAP else check;ra=m.r[31]
                for reg in n.SAVED:
                    if reg!='ra':m.r[R[reg]]=0xDEADBEEF
                m.r[2]=result&0xFFFFFFFF;m.pc=ra;m.next_pc=ra+4
            else:m.step()
        else:self.fail('token budget')
        self.assertFalse(m.load_hazards);self.assertEqual((m.hi,m.lo),(0xABCDEF01,0x10203040))
        self.assertEqual(m.r[:2],regs[:2]);self.assertEqual(m.r[3:],regs[3:])
        self.assertTrue(all(S<=p<p+z<=S+n.SIZE or SP-160<=p<p+z<=SP or(p,z)==(n.CONDITION,4)for p,z,v in m.writes))
        if name!='observe' or m.r[2]!=1:self.assertEqual(m.get(n.CONDITION),oldcondition)
        return m.r[2],calls
    def path(self,m,route,decision=0,prefix=(),check=1):
        for node in route_path(route,decision):
            self.point(m,node,prefix);v,c=self.call(m,'observe',check=check)
            self.assertEqual(v,1 if node[:2]==TARGET and check==1 else 0)
        return m.get(n.CONDITION)
    def test_all14_paths_prefix_zero_three_maximum_and_original_condition(self):
        for route,decision in [('player_165B3',0),('counter',0)]+[('player_171CD',i)for i in range(5)]:
            for flag in(0,1):
                for count in(0,3,16-len(MINT_TAILS[route])):
                    prefix=tuple(0x80115000+4*i for i in range(count));m=self.fixture(route,prefix)
                    initial=COND if not flag else COND&~1;m.put(n.CONDITION,initial)
                    self.assertEqual(self.call(m,'mint'),(1,[CAP]));self.assertEqual(self.path(m,route,decision,prefix),initial&~1)
                    self.assertEqual(m.get(S+n.VALID),0);self.assertEqual(self.call(m,'observe'),(0,[]))
    def test_failed_capture_and_failed_target_consume_without_change(self):
        for result in(0,2,-1):
            m=self.fixture();self.assertEqual(self.call(m,'mint',capture=result),(0,[CAP]));self.assertEqual(m.get(S+n.VALID),0)
            self.assertEqual(self.call(m,'mint'),(0,[]))
            m=self.fixture();self.call(m,'mint');self.assertEqual(self.path(m,'player_165B3',check=result),COND)
    def test_commit_repeat_missing_commit_unknownchild_and_owner_loss(self):
        for fault in('repeat','missing','child','root','seq','generation','overlay','depth','prefix'):
            prefix=(0x80115000,);m=self.fixture('counter',prefix);self.call(m,'mint')
            path=route_path('counter')
            for node in path:
                if fault=='missing'and node[:2]==COMMIT:continue
                self.point(m,node,prefix)
                if node==path[2]:
                    for key,addr in(('root',ROOT_FIELD),('seq',n.old.STATE+n.BRIDGE_REQUEST_SEQ),('generation',n.old.STATE+n.old.GEN),('overlay',n.OVERLAY),('depth',n.DEPTH),('prefix',n.STACK)):
                        if fault==key:m.put(addr,m.get(addr)+1)
                    if fault=='child':self.point(m,(0x20,0x8007420A,(0x80116F9F,)),prefix)
                self.call(m,'observe')
                if fault=='repeat'and node[:2]==COMMIT:self.call(m,'observe')
            self.assertEqual(m.get(S+n.VALID),0);self.assertEqual(m.get(n.CONDITION),COND)
    def test_reentry_busy_reset_and_new_sequence(self):
        m=self.fixture();self.assertEqual(self.call(m,'mint'),(1,[CAP]))
        self.assertEqual(self.call(m,'reset'),(0,[]));self.assertEqual(self.call(m,'mint'),(0,[]))
        m.put(n.old.STATE+n.BRIDGE_REQUEST_SEQ,2);self.assertEqual(self.call(m,'mint'),(1,[CAP]))
        first=route_path('player_165B3')[0];self.point(m,first)
        self.assertEqual(self.call(m,'observe'),(0,[]));self.assertEqual(self.call(m,'observe'),(0,[]))
        self.assertEqual(m.get(S+n.VALID),1)
        m.put(S+n.BUSY,1);self.assertEqual(self.call(m,'observe'),(0,[]));self.assertEqual(m.get(S+n.VALID),1)
        m.put(S+n.BUSY,0)
        for node in route_path('player_165B3')[1:]:
            self.point(m,node)
            if node[:2]==TARGET:
                def inspect(mm,pc):self.assertEqual(mm.get(S+n.VALID),0);self.assertEqual(mm.get(S+n.BUSY),1)
                self.assertEqual(self.call(m,'observe',callback=inspect),(1,[CHECK]))
            else:self.call(m,'observe')
    def test_second_complete_battle_and_reset_during_capture_or_check(self):
        m=self.fixture();self.call(m,'mint');self.path(m,'player_165B3')
        self.point(m,(0x93,0x80074046,MINT_TAILS['player_165B3']))
        m.put(n.old.STATE+n.BRIDGE_REQUEST_SEQ,2);m.put(n.CONDITION,COND)
        self.assertEqual(self.call(m,'mint'),(1,[CAP]));self.assertEqual(self.path(m,'player_165B3'),COND&~1)
        for at in(CAP,CHECK):
            m=self.fixture()
            def reset_inside(mm,pc):
                if pc!=at:return
                regs=mm.r[:];savedpc,savednext=mm.pc,mm.next_pc
                mm.pc=A.labels['reset'];mm.next_pc=mm.pc+4;mm.r[31]=RET
                for _ in range(1000):
                    if mm.pc==RET:break
                    mm.step()
                else:self.fail('nested reset')
                mm.r=regs;mm.pc=savedpc;mm.next_pc=savednext
            if at==CAP:
                self.assertEqual(self.call(m,'mint',callback=reset_inside),(0,[CAP]))
            else:
                self.call(m,'mint')
                for node in route_path('player_165B3'):
                    self.point(m,node);self.call(m,'observe',callback=reset_inside)
            self.assertEqual(m.get(S+n.VALID),0);self.assertEqual(m.get(n.CONDITION),COND)
    def test_bad_mint_stack_and_receipt_reject(self):
        for address,value in((n.IP,0x80074047),(n.OPCODE,0x92),(n.OVERLAY,0),(n.old.STATE+n.old.REQUEST_GEN,8),(n.old.STATE+n.old.VALID,0),(n.old.STATE+n.old.STAGE,2),(n.old.STATE+n.BRIDGE_REQUEST_SEQ,0),(n.DEPTH,17),(n.STACK,0xBAD),(n.old.STATE+n.old.KIND,9)):
            m=self.fixture();m.put(address,value);self.assertEqual(self.call(m,'mint'),(0,[]))
    def test_script_preimage_each_byte_and_ready_loss_rejected(self):
        from test_combat_commit_native import MAP
        if MAP.is_file():self.assertEqual(MAP.read_bytes()[n.SCRIPT-0x80116370:n.SCRIPT-0x80116370+len(n.PREIMAGE)],n.PREIMAGE)
        for off in range(len(n.PREIMAGE)):
            m=self.fixture();m.put(n.SCRIPT+off,n.PREIMAGE[off]^1,1)
            self.assertEqual(self.call(m,'mint'),(0,[]))
            m=self.fixture();self.call(m,'mint')
            for node in route_path('player_165B3')[:-1]:self.point(m,node);self.call(m,'observe')
            m.put(n.SCRIPT+off,n.PREIMAGE[off]^1,1);self.point(m,route_path('player_165B3')[-1])
            self.assertEqual(self.call(m,'observe'),(0,[]));self.assertEqual(m.get(n.CONDITION),COND)
        m=self.fixture();m.put(READY,0);self.assertEqual(self.call(m,'mint'),(0,[]))
        m=self.fixture();self.call(m,'mint');m.put(READY,0);self.point(m,route_path('player_165B3')[0]);self.call(m,'observe');self.assertEqual(m.get(S+n.VALID),0)
    def test_bounds(self):
        for kw in({'state':B+4},{'resource_check':S},{'root_field':S}):
            args=dict(base=B,state=S,resource_capture=CAP,resource_check=CHECK,root_field=ROOT_FIELD);args.update(kw)
            with self.assertRaises(ValueError):n.generate(**args)
if __name__=='__main__':unittest.main()
