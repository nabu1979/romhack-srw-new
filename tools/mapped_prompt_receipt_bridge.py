# SPDX-License-Identifier: MIT
"""UNINTEGRATED adapter-event to old anchored-receipt bridge.

No renderer/admission/loader/media. Old raw/poll/player21 hooks MUST NOT be
published. The old branch remains a bypass prototype, not a full-skip driver.
Old state is currently fixed by its immutable generator; explicit address must
match that implementation. All addresses in tests are provisional owned layout.
"""
from resident_loader import Asm,need
import mapped_final_prompt_adapter as new
import skip_single_press_v2 as old
from skip_core import IP,OPCODE,DEPTH,STACK,OVERLAY
BRIDGE_REQUEST_SEQ=44  # unused old metadata gap; owned by this bridge only
SAVED=new.SAVED+['ra']

def generate(base,adapter_state,old_state,adapter_entries,old_entries,ready_address=None):
    need(base%4==0 and 0x80200000<=base<0x80210000,'Explicit core address')
    need(old_state==old.STATE,'Immutable old generator has fixed metadata binding')
    need(adapter_state%4==0 and 0x80210100<=adapter_state<=0x80800000-new.STATE_SIZE,'Disjoint adapter metadata')
    for name in('observe','reset'):need(name in adapter_entries,'Adapter helper required')
    for name in('dispatch','root','restore'):need(name in old_entries,'Old helper required')
    if ready_address is not None:
        need(ready_address%4==0 and 0x80210000<=ready_address<0x80800000-4,'Owned MAP readiness')
        need(not adapter_state<=ready_address<adapter_state+new.STATE_SIZE and not old_state<=ready_address<old.STATE_END,'No readiness alias')
    a=Asm(base);serial=[0]
    def label(s):serial[0]+=1;return s+str(serial[0])
    def save(name):
        a.label(name);a.add('sp','sp',-64)
        for i,r in enumerate(SAVED):a.sw(r,i*4,'sp')
        a.li('t6',adapter_state);a.li('t5',old_state)
    def restore():
        for i,r in enumerate(SAVED):a.load(r,i*4,'sp')
        a.add('sp','sp',64)
    def read(address,dst='t0'):a.li('t7',address);a.load(dst,0,'t7')
    def eq(address,value,fail):read(address);a.li('t1',value);a.b(5,'t0','t1',fail)
    def clearold():a.sw('zero',old.VALID,'t5');a.sw('zero',old.STAGE,'t5')
    def top(kind,fail):
        eq(OVERLAY,1,fail);read(DEPTH,'t2');a.add('t0','t2',-1);a.i(11,'t1','t0',16,'sltiu');a.b(4,'t1','zero',fail)
        a.shift(0,'t0','t0',2);a.li('t1',STACK);a.rr(33,'t0','t0','t1','addu');a.load('t0',0,'t0')
        if kind==new.COUNTER:a.li('t1',0x80116F71);a.b(5,'t0','t1',fail)
        else:
            ok=label('topok');a.li('t1',0x801165B3);a.b(4,'t0','t1',ok)
            a.li('t1',0x801171CD);a.b(5,'t0','t1',fail);a.label(ok)
    save('dispatch')
    if ready_address is not None:
        eq(ready_address,1,'not_ready')
    # Exact known confirmation reentry supersedes any older battle intent.
    for kind,ip,op in[(new.PLAYER,0x8011731A,0x0A),(new.PLAYER,0x8011731D,0x2A),(new.COUNTER,0x801174D1,0x0A),(new.COUNTER,0x801174D4,0x0E)]:
        skip=label('notprompt');eq(IP,ip,skip);eq(OPCODE,op,skip);top(kind,skip);clearold();a.label(skip)
    a.load('t0',new.EVENT,'t6');a.b(4,'t0','zero','observe')
    # Any supplied event is consumed once, including malformed/stale events.
    a.sw('zero',new.EVENT,'t6');clearold()
    a.li('t1',new.PLAYER);a.b(4,'t0','t1','player_event')
    a.li('t1',new.COUNTER);a.b(5,'t0','t1','observe')
    eq(IP,0x801174E2,'observe');eq(OPCODE,0x0F,'observe');top(new.COUNTER,'observe')
    a.li('t4',new.COUNTER);a.jump('owner')
    a.label('player_event');eq(IP,0x80117332,'observe');eq(OPCODE,5,'observe');top(new.PLAYER,'observe')
    a.i(11,'t0','t2',16,'sltiu');a.b(4,'t0','zero','observe')
    a.li('t4',new.PLAYER)
    a.label('owner');a.load('t0',new.KIND,'t6');a.b(5,'t0','t4','observe')
    a.load('t0',new.ARMED,'t6');a.b(5,'t0','zero','observe')
    a.load('t0',new.GEN,'t6');a.load('t1',new.OWNER_GEN,'t6');a.b(5,'t0','t1','observe')
    a.load('t1',old.GEN,'t5');a.b(5,'t0','t1','observe')
    a.load('t0',new.COUNT,'t6');a.b(5,'t0','t2','observe')
    a.li('t3',STACK);a.add('t7','t6',new.PREFIX)
    a.label('compare');a.load('t0',0,'t3');a.load('t1',0,'t7');a.b(5,'t0','t1','observe')
    a.add('t3','t3',4);a.add('t7','t7',4);a.add('t2','t2',-1);a.b(5,'t2','zero','compare')
    a.load('t0',BRIDGE_REQUEST_SEQ,'t5');a.add('t0','t0',1);a.b(4,'t0','zero','observe')
    read(DEPTH,'t2');a.li('t0',new.PLAYER);a.b(4,'t4','t0','capready');a.add('t2','t2',-1)
    a.label('capready');a.sw('t2',old.CAP_DEPTH,'t5');a.sw('t4',old.KIND,'t5')
    a.li('t3',STACK);a.add('t7','t5',old.PREFIX);a.b(4,'t2','zero','publish')
    a.label('copy');a.load('t0',0,'t3');a.sw('t0',0,'t7');a.add('t3','t3',4);a.add('t7','t7',4);a.add('t2','t2',-1);a.b(5,'t2','zero','copy')
    a.label('publish');a.load('t0',BRIDGE_REQUEST_SEQ,'t5');a.add('t0','t0',1);a.sw('t0',BRIDGE_REQUEST_SEQ,'t5')
    a.load('t0',old.GEN,'t5');a.sw('t0',old.REQUEST_GEN,'t5')
    a.sw('zero',old.ANCHOR_DEPTH,'t5');a.li('t0',1);a.sw('t0',old.STAGE,'t5');a.sw('t0',old.VALID,'t5')
    if ready_address is not None:
        a.jump('observe');a.label('not_ready');clearold()
        a.sw('zero',new.EVENT,'t6');a.sw('zero',new.ARMED,'t6')
    a.label('observe');a.call(adapter_entries['observe']);restore();a.jump(old_entries['dispatch'])
    for name in('root','restore'):
        save(name);a.call(adapter_entries['reset']);restore();a.jump(old_entries[name])
    blob=a.finish();need(base+len(blob)<=0x80210000,'Core limit')
    return blob,a
