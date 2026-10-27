# SPDX-License-Identifier: MIT
"""Unintegrated real component callbacks for the presentation controller.

No fake display completion. All named entries must link actual reviewed modules.
Game state validity and normal-map resource predicate are explicit prerequisites;
this is not whole-game/rendering certification. No original commit is called.
"""
from resident_loader import Asm
from map_asset_preflight import SOURCE,PREFIX
from skip_live_snapshot import UNIT_BASE,MAP_BASE,BYTES
from map_vram_transaction import RESTORED
import skip_single_press_v2 as receipt
from mapped_prompt_receipt_bridge import BRIDGE_REQUEST_SEQ
FIELDS=('normal_admit','normal_live','snapshot','refresh','plan','assets','miss',
        'transaction','sequence_init','sequence_start','sequence_step','gpu','lease_validate')
GEN,SEQ,COOKIE,VALID=0,4,8,12
PROMPT_RETIRE,PROMPT_FRAME=16,20
PROMPT_RECORD=0x800F83E4;PROMPT_CALLBACK=0x80115EC0

def generate(base,entries,*,state,seal,actors,snapshot,refresh,plan,lease_state,gpu_state,
             task_state,sequence_state,ready,frame_address=0x800FE024,retire_player_prompt=False):
    if set(entries)!=set(FIELDS):raise ValueError('all real callback entries required')
    pointers=(base,state,seal,actors,snapshot,refresh,plan,lease_state,gpu_state,task_state,sequence_state,ready,*entries.values())
    if any(p&3 or not 0x80200000<=p<0x80800000 for p in pointers):raise ValueError('aligned highRAM ownership')
    spans=[(state,64),(seal,32),(actors,712),(snapshot,112),(refresh,112),(plan,40)]
    if any(p+n>0x80800000 for p,n in spans) or any(p<q+m and q<p+n for i,(p,n)in enumerate(spans)for q,m in spans[i+1:]):raise ValueError('owned state overlap')
    a=Asm(base)
    def read(p,r='t0',w=4):a.li('t7',p);a.load(r,0,'t7',w)
    def write(p,r):a.li('t7',p);a.sw(r,0,'t7')
    def check(p,v,fail='no'):read(p);a.ck('t0',v,fail)
    def enter(name):
        a.label(name);a.add('sp','sp',-32);a.sw('ra',0,'sp')
        for i in range(4):a.sw('a'+str(i),4+i*4,'sp')
    def leave(value=None):
        if value is not None:a.li('v0',value)
        a.load('ra',0,'sp');a.add('sp','sp',32);a.jr('ra')
    def call(name):a.call(entries[name])
    def copy(src,dst,n,label):
        a.mov('t0',src) if isinstance(src,str) else a.li('t0',src)
        a.mov('t1',dst) if isinstance(dst,str) else a.li('t1',dst)
        a.li('t2',n//4);a.label(label);a.load('t3',0,'t0');a.sw('t3',0,'t1')
        a.add('t0','t0',4);a.add('t1','t1',4);a.add('t2','t2',-1);a.b(5,'t2','zero',label)
    def compare(src,dst,n,label):
        a.mov('t0',src) if isinstance(src,str) else a.li('t0',src)
        a.li('t1',dst);a.li('t2',n//4);a.label(label)
        a.load('t3',0,'t0');a.load('t4',0,'t1');a.b(5,'t3','t4','no')
        a.add('t0','t0',4);a.add('t1','t1',4);a.add('t2','t2',-1);a.b(5,'t2','zero',label)
    def actor_address(role,is_map=False):
        read(snapshot+24+role*4,'t5')
        if is_map:a.shift(0,'t5','t5',5);a.li('t6',MAP_BASE)
        else:
            a.shift(0,'t6','t5',2);a.rr(33,'t6','t6','t5','addu');a.shift(0,'t6','t6',4)
            a.rr(33,'t5','t5','t6','addu');a.shift(0,'t5','t5',2);a.li('t6',UNIT_BASE)
        a.rr(33,'t5','t5','t6','addu')
    enter('admit')
    check(ready,1);check(lease_state,0);check(task_state,0)
    read(gpu_state);a.b(4,'t0','zero','gpu_reusable');a.ck('t0',RESTORED,'no');a.label('gpu_reusable')
    a.load('t0',8,'sp');a.b(4,'t0','zero','no')
    a.load('t0',4,'sp');a.add('t0','t0',1);a.b(4,'t0','zero','no');write(state+COOKIE,'t0')
    write(state+VALID,'zero');write(seal,'zero')
    if retire_player_prompt:
        write(state+PROMPT_RETIRE,'zero');write(state+PROMPT_FRAME,'zero')
    a.li('a0',0x80069504);a.li('a1',0x80065504);a.li('a2',0x80061504);read(0x800851B0,'a3')
    call('normal_admit');a.ck('v0',1,'no')
    call('snapshot');a.ck('v0',1,'no')
    a.li('a0',snapshot);a.li('a1',plan);call('plan');a.ck('v0',1,'no')
    a.li('a0',SOURCE);a.li('a1',PREFIX);call('assets');a.ck('v0',1,'no');call('miss')
    # Post-preflight recheck protects against a mismatched input pointer/owner;
    # trusted native IRQs do not modify these actor/result buffers concurrently.
    call('refresh');a.ck('v0',1,'no');compare(refresh,snapshot,112,'admit_records')
    for role in(0,1):
        actor_address(role);copy('t5',actors+role*324,324,'seal_unit'+str(role))
        actor_address(role,True);copy('t5',actors+648+role*32,32,'seal_map'+str(role))
    a.load('t0',4,'sp');write(state+GEN,'t0');a.load('t0',8,'sp');write(state+SEQ,'t0')
    write(seal+4,'t0');read(state+COOKIE);write(seal+8,'t0')
    for src,dst in ((snapshot+24,seal+12),(snapshot+28,seal+16),(snapshot+8,seal+20),(snapshot+12,seal+24)):
        read(src);write(dst,'t0')
    a.li('t0',UNIT_BASE);write(seal+28,'t0');a.li('t0',1);write(seal,'t0')
    call('sequence_init');a.li('t0',1);write(state+VALID,'t0');leave(1)
    enter('integrity');check(state+VALID,1);check(ready,1)
    if retire_player_prompt:
        read(state+PROMPT_RETIRE);a.b(4,'t0','zero','prompt_integrity_ok')
        a.add('t1','t0',-1);a.i(11,'t1','t1',2,'sltiu');a.b(4,'t1','zero','no')
        check(receipt.STATE+receipt.KIND,receipt.PLAYER);check(PROMPT_CALLBACK,0x800DAB20)
        check(PROMPT_RECORD,0x008B0004);check(PROMPT_RECORD+4,0x79C0008F);check(PROMPT_RECORD+8,0x0000010B)
        a.label('prompt_integrity_ok')
    for local,native in ((GEN,receipt.GEN),(SEQ,BRIDGE_REQUEST_SEQ)):
        read(state+local,'t0');read(receipt.STATE+native,'t1');a.b(5,'t0','t1','no')
    read(state+GEN);a.add('t0','t0',1);read(state+COOKIE,'t1');a.b(5,'t0','t1','no')
    call('normal_live');a.ck('v0',1,'no')
    call('refresh');a.ck('v0',1,'no');compare(refresh,snapshot,112,'live_records')
    for role in(0,1):
        actor_address(role);compare('t5',actors+role*324,324,'live_unit'+str(role))
        actor_address(role,True);compare('t5',actors+648+role*32,32,'live_map'+str(role))
    read(lease_state);a.b(4,'t0','zero','integrity_ok')
    read(state+SEQ,'a0');call('lease_validate');a.ck('v0',1,'no')
    a.label('integrity_ok');leave(1)
    for name,op in(('acquire',0),('restore',1)):
        enter(name);a.li('a0',op);read(state+SEQ,'a1');read(state+COOKIE,'a2');read(frame_address,'a3')
        call('transaction');leave()
    enter('start')
    if retire_player_prompt:
        # Native0E01/action0 at BF0AC clears only record head bit0. Original
        # postcombat177A7 repeats this idempotently;172F3 reopens next prompt.
        # No VMIP substitution, shared callback removal or VRAM clear.
        check(state+VALID,1,'fault');read(state+PROMPT_RETIRE)
        a.b(4,'t0','zero','prompt_first');a.ck('t0',1,'fault')
        check(receipt.STATE+receipt.KIND,receipt.PLAYER,'fault');check(PROMPT_CALLBACK,0x800DAB20,'fault')
        check(PROMPT_RECORD,0x008B0004,'fault');check(PROMPT_RECORD+4,0x79C0008F,'fault');check(PROMPT_RECORD+8,0x0000010B,'fault')
        read(state+PROMPT_FRAME,'t4');read(frame_address)
        a.rr(43,'t1','t0','t4','sltu');a.b(5,'t1','zero','fault');a.b(4,'t0','t4','pending')
        a.li('t0',2);write(state+PROMPT_RETIRE,'t0');a.jump('prompt_sequence')
        a.label('prompt_first');read(receipt.STATE+receipt.KIND)
        a.li('t1',receipt.COUNTER);a.b(4,'t0','t1','prompt_sequence');a.ck('t0',receipt.PLAYER,'fault')
        read(PROMPT_CALLBACK);a.b(4,'t0','zero','prompt_sequence');a.ck('t0',0x800DAB20,'fault')
        read(PROMPT_RECORD);a.i(12,'t1','t0',1,'andi');a.b(4,'t1','zero','prompt_sequence')
        a.ck('t0',0x008B0005,'fault');check(PROMPT_RECORD+4,0x79C0008F,'fault');check(PROMPT_RECORD+8,0x0000010B,'fault');read(PROMPT_RECORD);a.li('t1',0xFFFFFFFE);a.rr(36,'t0','t0','t1','and');write(PROMPT_RECORD,'t0')
        a.li('t0',1);write(state+PROMPT_RETIRE,'t0');read(frame_address);write(state+PROMPT_FRAME,'t0');leave(0)
        # One native enqueue/next-prefence-drain is required before first task.
        a.label('prompt_sequence')
    read(state+SEQ,'a0');read(state+COOKIE,'a1');call('sequence_start')
    a.ck('v0',1,'fault');leave(1)
    enter('step');read(state+SEQ,'a0');read(state+COOKIE,'a1');call('sequence_step')
    a.li('t0',1);a.b(4,'v0','t0','pending');a.li('t0',2);a.b(5,'v0','t0','fault');leave(1)
    # Sequencer's native DrawSync-style callback:0 idle,1 wait,-1 uncertain.
    enter('fence');a.li('a0',4);read(state+SEQ,'a1');read(frame_address,'a2');read(state+COOKIE,'a3');call('gpu')
    a.li('t0',1);a.b(4,'v0','t0','pending');a.b(4,'v0','zero','fence_busy');leave(-1)
    a.label('fence_busy');leave(1)
    a.label('pending');leave(0)
    a.label('fault');leave(-2)
    a.label('no');leave(0)
    raw=a.finish()
    if base+len(raw)>0x80800000 or any(base<p+n and p<base+len(raw)for p,n in spans):raise ValueError('code/state overlap')
    if any(base<=p<base+len(raw)for p in entries.values()):raise ValueError('callback inside master')
    return raw,a
