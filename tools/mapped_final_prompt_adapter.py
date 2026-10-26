# SPDX-License-Identifier: MIT
"""UNINTEGRATED NEW final-prompt mapped-input adapter.

No early21 hook, raw epoch, renderer, commit, media or loader integration.
Caller MUST invoke observe at every VM dispatch and reset at root/restore.
Accepted event is an input-boundary event only, not a durable skip receipt:
consumer must independently admit/own it before leaving the prompt.
"""
from resident_loader import Asm,need
from skip_core import IP,OPCODE,DEPTH,STACK,OVERLAY
GEN,OWNER_GEN,KIND,COUNT,ARMED,EVENT=0,4,8,12,16,20
PREFIX=32
STATE_SIZE=128
COUNTER,PLAYER=1,2
HOOKS={'player':(0x801381CC,(0x10400008,0x30820020)),
       'counter':(0x800BF2A8,(0x30620020,0x3C018010))}
SAVED=['at','v0','v1','a0','a1','a2','a3']+[f't{i}'for i in range(8)]
FRAME=64

def generate(base,state,ready_address=None):
    need(base%4==0 and state%4==0,'Aligned explicit ownership addresses')
    need(0x80200000<=base<0x80210000 and 0x80210000<=state<0x80800000-STATE_SIZE,'Expanded RAM symbolic bounds')
    if ready_address is not None:
        need(ready_address%4==0 and 0x80210000<=ready_address<0x80800000-4,'Owned MAP readiness word')
        need(not state<=ready_address<state+STATE_SIZE,'Readiness/state alias')
    a=Asm(base);seq=[0]
    def label(stem):seq[0]+=1;return stem+str(seq[0])
    def save(name):
        a.label(name);a.add('sp','sp',-FRAME)
        for i,r in enumerate(SAVED):a.sw(r,i*4,'sp')
        a.li('t6',state)
    def restore():
        for i,r in enumerate(SAVED):a.load(r,i*4,'sp')
        a.add('sp','sp',FRAME)
    def clear():
        for off in(ARMED,EVENT,KIND,COUNT):a.sw('zero',off,'t6')
    def read(address,dst='t0',width=4):a.li('t7',address);a.load(dst,0,'t7',width)
    def equal(address,value,fail,width=4):read(address,width=width);a.li('t1',value);a.b(5,'t0','t1',fail)
    def bounds(fail):
        read(DEPTH,'t2');a.add('t0','t2',-1);a.i(11,'t1','t0',16,'sltiu');a.b(4,'t1','zero',fail)
    def top(kind,fail):
        equal(OVERLAY,1,fail);bounds(fail)
        a.add('t0','t2',-1);a.shift(0,'t0','t0',2);a.li('t1',STACK);a.rr(33,'t0','t0','t1','addu');a.load('t0',0,'t0')
        if kind==COUNTER:a.li('t1',0x80116F71);a.b(5,'t0','t1',fail)
        else:
            done=label('top');a.li('t1',0x801165B3);a.b(4,'t0','t1',done)
            a.li('t1',0x801171CD);a.b(5,'t0','t1',fail);a.label(done)
    def owner(kind,fail):
        a.load('t0',KIND,'t6');a.li('t1',kind);a.b(5,'t0','t1',fail)
        a.load('t0',GEN,'t6');a.load('t1',OWNER_GEN,'t6');a.b(5,'t0','t1',fail)
        bounds(fail);a.load('t0',COUNT,'t6');a.b(5,'t0','t2',fail)
        a.li('t3',STACK);a.add('t4','t6',PREFIX);loop=label('compare');a.label(loop)
        a.load('t0',0,'t3');a.load('t1',0,'t4');a.b(5,'t0','t1',fail)
        a.add('t3','t3',4);a.add('t4','t4',4);a.add('t2','t2',-1);a.b(5,'t2','zero',loop)
    def bind(kind):
        read(DEPTH,'t2');a.sw('t2',COUNT,'t6');a.li('t3',STACK);a.add('t4','t6',PREFIX)
        loop=label('capture');a.label(loop);a.load('t0',0,'t3');a.sw('t0',0,'t4')
        a.add('t3','t3',4);a.add('t4','t4',4);a.add('t2','t2',-1);a.b(5,'t2','zero',loop)
        a.load('t0',GEN,'t6');a.sw('t0',OWNER_GEN,'t6');a.li('t0',kind);a.sw('t0',KIND,'t6')
        a.li('t0',1);a.sw('t0',ARMED,'t6');a.sw('zero',EVENT,'t6')
    for name,kind,ip,opcode,inputreg in [('player',PLAYER,0x8011731F,0x2A,'a0'),('counter',COUNTER,0x801174D5,0x0E,'v1')]:
        save(name);fail=name+'_clear';done=name+'_done';arm=name+'_arm'
        if ready_address is not None:equal(ready_address,1,fail)
        equal(IP,ip,fail);equal(OPCODE,opcode,fail);top(kind,fail)
        if kind==PLAYER:
            a.li('t0',1);a.b(5,'a2','t0',fail)  # exact mode01, not heldmode41
        else:
            read(0x80116180,width=1);a.li('t1',0x80100D2C);a.rr(33,'t0','t0','t1','addu');a.load('t0',0,'t0',1)
            a.li('t1',0x800FDE18);a.rr(33,'t0','t0','t1','addu');a.load('t0',0,'t0',1);a.b(5,'t0','zero',fail)
        # Port1 logical bank. No physical/raw identity or raw sample epoch.
        read(0x800FDE7C);a.i(12,'t0','t0',0xFFFF,'andi')
        a.i(12,'t1',inputreg,0xFFFF,'andi')
        # Only an actually quiet released prompt arms. Queued native input
        # or another button invalidates rather than being hidden by Square.
        a.b(5,'t0','zero',name+'_pressed');a.b(4,'t1','zero',arm);a.jump(fail)
        a.label(name+'_pressed');a.li('t2',0x80);a.b(5,'t0','t2',fail);a.b(5,'t1','t2',fail)
        a.load('t0',ARMED,'t6');a.li('t1',1);a.b(5,'t0','t1',fail)
        owner(kind,fail);a.sw('zero',ARMED,'t6');a.li('t0',kind);a.sw('t0',EVENT,'t6')
        a.i(13,'t0',inputreg,0x20,'ori');a.sw('t0',SAVED.index(inputreg)*4,'sp');a.jump(done)
        a.label(arm);bind(kind);a.jump(done)
        a.label(fail);clear()
        a.label(done);restore()
        address,pre=HOOKS[name]
        # Branch hook must keep its exact branch/delay semantics: emit the
        # original pair at original address is impossible here, so player
        # branch target is relocated explicitly with the same delay action.
        if kind==PLAYER:
            target=label('player_mode_skip')
            a.fix.append((len(a.rows),target,'branch'));a.emit((4<<26)|(2<<21),'beq v0,zero,original_mode_skip')
            a.emit(0x30820020,'andi v0,a0,20 (native delay slot)')
            a.jump(0x801381D4);a.label(target);a.jump(0x801381F0)
        else:
            for word in pre:a.emit(word,'native counter preimage')
            a.jump(address+8)
    save('observe')
    if ready_address is not None:equal(ready_address,1,'observe_clear')
    a.load('t0',KIND,'t6');a.li('t1',PLAYER);a.b(4,'t0','t1','observe_player')
    a.li('t1',COUNTER);a.b(5,'t0','t1','observe_clear')
    top(COUNTER,'observe_clear');owner(COUNTER,'observe_clear')
    read(IP);a.li('t1',0x801174D1);a.b(4,'t0','t1','observe_wait')
    a.li('t1',0x801174D4);a.b(5,'t0','t1','observe_clear')
    equal(OPCODE,0x0E,'observe_clear');a.jump('observe_done')
    a.label('observe_player');top(PLAYER,'observe_clear');owner(PLAYER,'observe_clear')
    read(IP);a.li('t1',0x8011731A);a.b(4,'t0','t1','observe_wait')
    a.li('t1',0x8011731D);a.b(5,'t0','t1','observe_clear')
    equal(OPCODE,0x2A,'observe_clear');a.jump('observe_done')
    a.label('observe_wait');equal(OPCODE,0x0A,'observe_clear');a.jump('observe_done')
    a.label('observe_clear');clear()
    a.label('observe_done');restore();a.jr('ra')
    save('reset');clear();a.load('t0',GEN,'t6');a.add('t0','t0',1);a.sw('t0',GEN,'t6');restore();a.jr('ra')
    save('init')
    for off in range(0,STATE_SIZE,4):a.sw('zero',off,'t6')
    restore();a.li('v0',1);a.jr('ra')
    blob=a.finish();need(base+len(blob)<=0x80210000,'Explicit code owner bound');return blob,a
