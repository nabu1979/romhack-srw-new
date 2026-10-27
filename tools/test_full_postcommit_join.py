# SPDX-License-Identifier: MIT
"""Integrated HP lifecycle -> native commit -> one-shot original join.
Explicit DMA/CLUT and initial-state models; not real-GPU/input acceptance.
"""
import unittest
from test_full_skip_lifecycle import Lifecycle,DISPATCH,IP,OPCODE,RECORD,BOOT,MAP
import postcommit_join_native as token
REPORT=[]
@unittest.skipUnless(BOOT.is_file()and MAP.is_file(),'private originals unavailable')
class JoinLifecycleTests(unittest.TestCase):
 def test_three_routes_and_lethal_original_join(self):
  for name,counter,moved,records in [('player_hit',False,False,[(0x40870,250)]),('moved_hit',False,True,[(0x40870,250)]),('counter_hit',True,False,[(0x40870,250)]),('player_lethal',False,False,[(0x40C70,1200)])]:
   with self.subTest(case=name):
    f=Lifecycle(records,counter=counter,prompt_active=not counter);m=f.m
    if moved:
     from skip_core import DEPTH,STACK
     import skip_single_press_v2 as receipt
     stack=(0x80116000,0x801165A2,0x801171CD,0x80117340)
     m.put(DEPTH,len(stack));m.put(receipt.STATE+receipt.CAP_DEPTH,len(stack)-1);m.put(receipt.STATE+receipt.ANCHOR_DEPTH,len(stack))
     for i,v in enumerate(stack):m.put(STACK+4*i,v);m.put(receipt.STATE+receipt.PREFIX+4*i,v)
    frames=f.run()
    details={key:{label:m.executed.count(pc)for label,pc in f.components[key]['labels'].items()if label in ('capture','check','mint','reject','clear')}for key in ('postcommit_token','postcommit_resources','postcommit_ownership')}
    self.assertEqual(m.get(f.addr['join_token']+token.VALID),1,('real postrestore resource capture must pass',details))
    flag1=m.get(0x800fed60,1);route=f.continue_to_commit();reached=False
    for count in range(800000):
     if m.pc==DISPATCH and m.get(IP)==0x801177A8:reached=True;break
     if m.pc==DISPATCH and m.get(IP)==0x80117C67:self.fail(('unexpected native MAP reconstruction',name))
     m.step()
    self.assertTrue(reached)
    self.assertEqual(m.get(f.addr['join_token']+token.VALID),0)
    self.assertEqual(m.get(0x800fed60,1),flag1);self.assertEqual(m.get(OPCODE),0x0E)
    self.assertEqual(m.executed.count(0x80141FB4),1)
    self.assertEqual(f.capture(RECORD,160),f.original_results);self.assertFalse(m.load_hazards)
    REPORT.append(dict(case=name,frames=frames,core_sha256=f.manifest['code_sha256'],
     original_commit_entries=1,postcommit_join='801177A7 original close',global_flag1_unchanged=True,
     reconstruction_child_entered=False,real_resource_guard=True,terminal_to_join_instructions=count,
     limits='Synthetic initial normalMAP/record/UI state and explicit DMA/CLUT model. Full adapter input and actual GPU not executed; stop before close/scenario/defeat tail.'))
    print('postcommit join',name,frames,count,'PASS',flush=True)
if __name__=='__main__':unittest.main()
