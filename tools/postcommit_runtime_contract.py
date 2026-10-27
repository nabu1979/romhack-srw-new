# SPDX-License-Identifier: MIT
"""Unlinked completed-display ownership adapter. No queue waits or GPU calls.

capture is called before successful terminal RESULT1 is consumed; check after
RESULT0. Both require the same restored presentation GEN/SEQ/cookie. Resource
callbacks perform their separate source/binding checks, not actor-HP equality.
"""
from resident_loader import Asm
import skip_single_press_v2 as receipt
from mapped_prompt_receipt_bridge import BRIDGE_REQUEST_SEQ

def generate(base,*,controller,master,transaction,gpu,lease,task,sequence,ready,capture,check):
    ps=(base,controller,master,transaction,gpu,lease,task,sequence,ready,capture,check)
    if any(type(p)is not int or p&3 or not 0x80200000<=p<0x80800000 for p in ps):raise ValueError('aligned explicit highRAM ownership')
    a=Asm(base)
    def read(p,r='t0'):a.li('t7',p);a.load(r,0,'t7')
    def eq(p,v):read(p);a.ck('t0',v,'reject')
    def same(p,q):read(p);read(q,'t1');a.b(5,'t0','t1','reject')
    for name,result,entry in [('capture',1,capture),('check',0,check)]:
        a.label(name);a.add('sp','sp',-24);a.sw('ra',0,'sp')
        for i in range(4):a.sw('a'+str(i),4+i*4,'sp')
        for p,v in ((controller,6),(controller+16,result),(master+12,1),(transaction,10),
                    (transaction+20,0),(gpu,4),(gpu+16,0),(gpu+20,0),(lease,0),
                    (lease+4,0),(task,0),(sequence,2),(ready,1)):
            eq(p,v)
        read(receipt.STATE+BRIDGE_REQUEST_SEQ);a.b(4,'t0','zero','reject')
        for p in (controller+8,master+4,transaction+4,gpu+4,sequence+4):same(p,receipt.STATE+BRIDGE_REQUEST_SEQ)
        for p in (controller+4,master):same(p,receipt.STATE+receipt.GEN)
        same(receipt.STATE+receipt.REQUEST_GEN,receipt.STATE+receipt.GEN)
        read(receipt.STATE+receipt.GEN,'t1');a.add('t1','t1',1);a.b(4,'t1','zero','reject')
        for p in (master+8,transaction+8,gpu+8,sequence+8):
            read(p);a.b(5,'t0','t1','reject')
        a.call(entry);a.jump('return')
    a.label('reject');a.li('v0',0)
    a.label('return');a.load('ra',0,'sp')
    for i in range(4):a.load('a'+str(i),4+i*4,'sp')
    a.add('sp','sp',24);a.jr('ra')
    b=a.finish();end=base+len(b)
    if end>0x80800000 or any(base<=p<end for p in ps[1:]):raise ValueError('code alias')
    return b,a
