# SPDX-License-Identifier: MIT
"""Start native graphics tasks without executing a main-VM subroutine.

Unintegrated. Caller owns 93/lease/queue/assets/callbacks, positive maxHP and the
original map-coordinate/terrain read dependencies. No VM frame construction,
08 return, result commit, GPU calls, or lease restoration here.
"""
from resident_loader import Asm
from map_display_scripts import generate as scripts_generate
from map_display_lease import STATE_BYTES as LEASE_STATE_BYTES
KINDS=('number','gauge','gauge_zero','miss')
DEFAULT=dict(base=0x805B0000,state=0x805B3000,scripts=0x805B4000,
 scripts_end=0x805B5000,lease_state=0x80584000,pool=0x80585000)
# state+0 phase(0 idle,1 running,3 fault),+4 savedDC48,+8 savedRA,
# +12 token,+16 kind,+20 expectedtaskIP. state32B caller initializedzero.

def generate(**overrides):
    c={**DEFAULT,**overrides}
    if set(c)!=set(DEFAULT):raise ValueError('unknown layout field')
    if any(v&3 or not 0x80200000<=v<0x80800000 for v in c.values()):raise ValueError('highRAM alignment')
    if not c['base']<c['state'] or not c['state']+32<=c['scripts']<c['scripts_end']:raise ValueError('code/state/script overlap')
    spans=[(c['base'],c['base']+4),(c['state'],c['state']+32),(c['scripts'],c['scripts_end']),(c['lease_state'],c['lease_state']+LEASE_STATE_BYTES),(c['pool'],c['pool']+24576)]
    if any(hi>0x80800000 for lo,hi in spans) or any(x<d and y>z for i,(x,y)in enumerate(spans)for z,d in spans[i+1:]):raise ValueError('owner overlap')
    script,sa=scripts_generate(c['scripts'],c['scripts_end']);a=Asm(c['base']);state=c['state'];pool=c['pool']
    def read(addr,r='t0'):
        a.li('t6',addr);a.load(r,0,'t6')
    def write(addr,r):
        a.li('t6',addr);a.sw(r,0,'t6')
    def check(addr,value,fail='reject'):
        read(addr);a.ck('t0',value,fail)
    def owner():
        a.b(4,'a0','zero','reject');check(c['lease_state'],1)
        read(c['lease_state']+4);a.b(5,'t0','a0','reject');check(0x80116328,pool)
    def empty(label,notempty):
        a.li('t0',pool);a.li('t1',24576//4);a.label(label)
        a.load('t2',0,'t0');a.b(5,'t2','zero',notempty)
        a.add('t0','t0',4);a.add('t1','t1',-1);a.b(5,'t1','zero',label)
    a.label('start');owner();check(state,0);check(state+12,0)
    a.i(11,'t0','a1',4,'sltiu');a.b(4,'t0','zero','reject')
    # Original map-unit domain is72; reject before indexed association read.
    a.i(11,'t0','a2',72,'sltiu');a.b(4,'t0','zero','reject')
    # a3 is signed display delta, zero or negative magnitude <=0x1ffff.
    a.rr(35,'t0','zero','a3','subu');a.li('t1',0x20000);a.rr(43,'t0','t0','t1','sltu');a.b(4,'t0','zero','reject')
    a.i(11,'t0','a1',2,'sltiu');a.b(5,'t0','zero','ordinary_kind')
    a.b(5,'a3','zero','reject');a.jump('kind_ok')
    a.label('ordinary_kind');a.li('t0',1);a.b(5,'a1','t0','kind_ok');a.b(4,'a3','zero','reject')
    a.label('kind_ok')
    # Associated-unit remap is unsupported by this admission component.
    a.shift(0,'t0','a2',5);a.li('t1',0x80100E47);a.rr(33,'t0','t0','t1','addu');a.load('t0',0,'t0',1)
    a.i(12,'t0','t0',1,'andi');a.b(5,'t0','zero','reject')
    empty('start_empty','reject')
    write(state+8,'ra');write(state+12,'a0');write(state+16,'a1')
    read(0x800FDC48);write(state+4,'t0')
    a.li('t0',1);write(state,'t0')
    write(0x8015BA9C,'a2');write(0x8015BAA0,'a3')
    read(0x800FEB3C);a.li('t1',0xfffffffc);a.rr(36,'t0','t0','t1','and');write(0x800FEB3C,'t0')
    for i,name in enumerate(KINDS):
        a.li('t0',i);a.b(4,'a1','t0','start_'+name)
    a.jump('fault')
    for name in KINDS:
        main=sa.labels['main_'+name];off=main-c['scripts']
        if script[off+4:off+6]!=b'\x2b\x0d' or script[off+14:off+17]!=b'\x2b\x01\x80':raise ValueError('native argument layout drift')
        a.label('start_'+name)
        a.li('t0',sa.labels[name]);write(state+20,'t0')
        a.li('t0',main+5);write(0x800FDC48,'t0');a.call(0x8014DF98)
        read(state+4);write(0x800FDC48,'t0');a.ck('v0',0x6008,'fault')
        a.li('t0',main+15);write(0x800FDC48,'t0');a.call(0x8014CDF0)
        read(state+4);write(0x800FDC48,'t0');a.ck('v0',0x6008,'fault')
        read(pool+32*256+0xf0);a.ck('t0',sa.labels[name],'fault')
        read(pool+32*256+4);a.i(12,'t0','t0',1,'andi');a.b(4,'t0','zero','fault')
        a.li('v0',1);a.jump('return_saved')
    a.label('fault');read(state+4);write(0x800FDC48,'t0');a.li('t0',3);write(state,'t0');a.li('v0',0)
    a.label('return_saved');read(state+8,'ra');a.jr('ra')
    # poll(token):2 retired+ready,1 stillrunning,0 rejected/fault. No GPU claim.
    # Original FF uses memset(...,0,0x100) at EA848 (linked children)
    # and EA8C8 (self); actual runner+poll test includes detached digit FFs.
    a.label('poll');owner();check(state,1)
    read(state+12);a.b(5,'t0','a0','reject');empty('poll_empty','running')
    read(0x800FEB3C);a.i(12,'t0','t0',1,'andi');a.b(4,'t0','zero','poll_fault')
    write(state,'zero');write(state+12,'zero');a.li('v0',2);a.jr('ra')
    a.label('poll_fault');a.li('t0',3);write(state,'t0');a.jump('reject')
    a.label('running');a.li('v0',1);a.jr('ra')
    a.label('reject');a.li('v0',0);a.jr('ra')
    blob=a.finish()
    if c['base']+len(blob)>state:raise ValueError('code capacity')
    spans[0]=(c['base'],c['base']+len(blob))
    if any(x<d and y>z for i,(x,y)in enumerate(spans)for z,d in spans[i+1:]):raise ValueError('actual code owner overlap')
    return blob,a,script,sa,c
