# SPDX-License-Identifier: MIT
"""Reference-state tests; mock resource predicate, no MIPS or GPU execution."""
import hashlib,json,unittest
from pathlib import Path
from postcommit_join_model import JoinModel,Owner,route_path,MINT_TAILS,COMMIT,TARGET,INVALIDATIONS
ROOT=Path(__file__).resolve().parents[1]
TRACE=ROOT/'private/user_states/v005-lethal-20261027T0332/NATIVE_POSTCOMMIT_PATHS.json'
O=Owner(7,1,0x80073000,1);COND=0xA5A5A5A1
class ModelTests(unittest.TestCase):
    def setup_model(self,route='player_165B3',prefix=(),owner=O):
        m=JoinModel();self.assertTrue(m.mint(success_terminal=True,owner=owner,route=route,stack=prefix+MINT_TAILS[route],resources=b'explicit mock seal'));return m
    def observe(self,m,node,prefix=(),owner=O,guard=lambda seal:True,condition=COND):
        op,ip,tail=node;stack=prefix+tail
        return m.observe(owner=owner,opcode=op,ip=ip,depth=len(stack),stack=stack,condition=condition,resource_guard=guard)
    def run_path(self,m,path,prefix=(),owner=O,guard=lambda seal:True):
        values=[self.observe(m,n,prefix,owner,guard)for n in path]
        self.assertEqual(values[:-1],[COND]*(len(path)-1));return values[-1]
    def test_fourteen_native_cases_prefix_zero_three_and_limit(self):
        cases=[('player_165B3',0),('counter',0)]+[('player_171CD',i)for i in range(5)]
        for route,decision in cases:
            for flag in(False,True):
                for n in(0,3,16-len(MINT_TAILS[route])):
                    prefix=tuple(0x80115000+4*i for i in range(n));m=self.setup_model(route,prefix)
                    cond=COND if not flag else COND&~1
                    for node in route_path(route,decision):
                        result=self.observe(m,node,prefix,condition=cond)
                        self.assertEqual(result,cond&~1 if node[:2]==TARGET else cond)
                    self.assertIsNone(m.seal)
    @unittest.skipUnless(TRACE.is_file(),'private native trace not available')
    def test_hand_graph_equals_all_fourteen_source_traces_to_target(self):
        rows=json.loads(TRACE.read_text())['rows'];self.assertEqual(len(rows),14)
        facts=[{k:r[k]for k in('route','decision','fixture_flag1','dispatch_path')}for r in rows]
        self.assertEqual(hashlib.sha256(json.dumps(facts,sort_keys=True,separators=(',',':')).encode()).hexdigest(),'12c08bae6a08203b0a902cebedc88dcb94fdad5a68257a499d7c7eda45aaa214')
        for row in rows:
            prefix=() if row['route']=='player_171CD' else (0x80116000,)
            observed=[]
            for node in row['dispatch_path']:
                depth,stack=node['stack'];stack=tuple(int(x,16)for x in stack);self.assertEqual(depth,len(stack));self.assertEqual(stack[:len(prefix)],prefix)
                point=(int(node['opcode'],16),int(node['ip'],16),stack[len(prefix):]);observed.append(point)
                if point[:2]==TARGET:break
            self.assertEqual(tuple(observed),route_path(row['route'],row['decision']))
    def test_owner_tail_depth_child_and_missing_commit_clear(self):
        for kind in('root','seq','generation','overlay','tail','depth','child','missingcommit'):
            m=self.setup_model(prefix=(0x11111111,));path=route_path('player_165B3');node=path[0];owner=O;stack=(0x11111111,)+node[2];depth=len(stack)
            if kind in('root','seq','generation','overlay'):
                owner=Owner(O.gen+(kind=='generation'),O.seq+(kind=='seq'),O.root+4*(kind=='root'),O.overlay+(kind=='overlay'))
            elif kind=='tail':stack=stack[:-1]+(0x80116F99,)
            elif kind=='depth':depth-=1
            elif kind=='child':node=(0x20,0x8007420A,node[2]+(0x80116F9F,));stack=(0x11111111,)+node[2];depth=len(stack)
            elif kind=='missingcommit':node=path[-1]
            self.assertEqual(m.observe(owner=owner,opcode=node[0],ip=node[1],depth=depth,stack=stack,condition=COND,resource_guard=lambda s:True),COND)
            self.assertIsNone(m.seal)
    def test_missing_commit_and_real_counter_child_ingress_clear(self):
        m=self.setup_model();path=route_path('player_165B3')
        for node in path:
            if node[:2]!=COMMIT:self.assertEqual(self.observe(m,node),COND)
        self.assertIsNone(m.seal)
        m=self.setup_model('counter',prefix=(0x12345678,))
        for node in route_path('counter')[:3]:self.observe(m,node,(0x12345678,))
        child=(0x20,0x8007420A,(0x80116F9F,))
        self.assertEqual(self.observe(m,child,(0x12345678,)),COND);self.assertIsNone(m.seal)
        self.assertEqual(self.observe(m,route_path('counter')[-1],(0x12345678,)),COND)
    def test_commit_reentry_rejects_and_other_reentry_keeps_route(self):
        m=self.setup_model();path=route_path('player_165B3')
        for node in path:
            if node[:2]==COMMIT:
                self.observe(m,node);self.observe(m,node);self.assertIsNone(m.seal);break
            self.assertEqual(self.observe(m,node),COND);self.assertEqual(self.observe(m,node),COND)
        self.assertEqual(self.observe(m,path[-1]),COND)
    def test_resource_fail_exception_repeat_and_reentry_never_override(self):
        for guard in(lambda s:False,lambda s:1,lambda s:1/0):
            m=self.setup_model();self.assertEqual(self.run_path(m,route_path('player_165B3'),guard=guard),COND)
            self.assertEqual(self.observe(m,route_path('player_165B3')[-1]),COND)
        m=self.setup_model();calls=[]
        def guard(seal):
            calls.append(seal);self.assertIsNone(m.seal);self.assertEqual(self.observe(m,route_path('player_165B3')[-1]),COND);return True
        self.assertEqual(self.run_path(m,route_path('player_165B3'),guard=guard),COND&~1);self.assertEqual(len(calls),1)
    def test_events_failed_mint_overflow_and_second_battle(self):
        for event in INVALIDATIONS:
            m=self.setup_model();m.event(event);self.assertEqual(self.observe(m,route_path('player_165B3')[-1]),COND)
        for status in(False,None,1):
            m=JoinModel();self.assertFalse(m.mint(success_terminal=status,owner=O,route='counter',stack=MINT_TAILS['counter']))
        m=JoinModel();self.assertFalse(m.mint(success_terminal=True,owner=O,route='counter',stack=(0,)*16+MINT_TAILS['counter']))
        m=self.setup_model();self.assertEqual(self.run_path(m,route_path('player_165B3')),COND&~1)
        self.assertFalse(m.mint(success_terminal=True,owner=O,route='player_165B3',stack=MINT_TAILS['player_165B3']))
        owner=Owner(7,2,O.root,1);self.assertTrue(m.mint(success_terminal=True,owner=owner,route='counter',stack=MINT_TAILS['counter']))
        self.assertEqual(self.run_path(m,route_path('counter'),owner=owner),COND&~1)
if __name__=='__main__':unittest.main()
