# SPDX-License-Identifier: MIT
"""Anchored single-press v2 prototype; v001 remains immutable.

Raw rising edge, not repeat/held input. Unsupported VM restores,
script paths and callers lose the receipt and keep native behavior. This is a
synthetic-tested candidate, not a gameplay-verified feature. No actor/target
identity or result-equivalence claim. Metadata is explicitly loader-owned.
"""
import struct
from resident_loader import Asm, ORIGINAL_SHA, MEM8_SHA, sha, need, make_contract
from skip_core import IP, OPCODE, DEPTH, STACK, OVERLAY, HELD, CONDITION

ENTRY, STATE, STATE_END = 0x80200000, 0x80210000, 0x80210100
EPOCH, EDGE, USED, GEN, VALID, REQUEST_GEN, STAGE, EDGE_VALID = range(0, 32, 4)
KIND, CAP_DEPTH, ANCHOR_DEPTH, PREFIX = 32, 36, 40, 64
COUNTER, PLAYER = 1, 2
PLAYER_HOOK = (0x800F775C, 0x801367E0)
SAVED = ['at','v0','v1','a0','a1','a2','a3'] + [f't{i}' for i in range(8)]
FRAME = 64
HOOKS = {
    'branch': (0x800C9FD0, (0x3C028010, 0x8C42174C)),
    'raw': (0x800DCCFC, (0x8CC20000, 0x8CA30000)),
    'poll': (0x800BF2A8, (0x30620020, 0x3C018010)),
    'root': (0x800B6B90, (0x3C028007, 0x8C42253C)),
    'restore': (0x800B6D3C, (0x27BDFFF0, 0x0080C021)),
    'dispatch': (0x800B6E98, (0x3C028010, 0x8C42DC4C)),
}


def generate():
    a = Asm(ENTRY)

    def save(name):
        a.label(name)
        a.add('sp', 'sp', -FRAME)
        for i, r in enumerate(SAVED): a.sw(r, i*4, 'sp')
        a.li('t6', STATE)

    def restore():
        for i, r in enumerate(SAVED): a.load(r, i*4, 'sp')
        a.add('sp', 'sp', FRAME)

    def replay(name):
        restore()
        address, preimage = HOOKS[name]
        for w in preimage: a.emit(w, 'original '+name)
        a.jump(address+8)

    def read(address, dst='t0', width=4):
        a.li('t7', address); a.load(dst, 0, 't7', width)

    def equal(address, value, fail, width=4):
        read(address, width=width); a.li('t1', value); a.b(5,'t0','t1',fail)

    def context(ip, opcode, top, fail):
        equal(IP, ip, fail); equal(OPCODE, opcode, fail); equal(OVERLAY,1,fail)
        read(DEPTH); a.add('t0','t0',-1); a.i(11,'t1','t0',16,'sltiu')
        a.b(4,'t1','zero',fail); a.shift(0,'t0','t0',2)
        a.li('t1',STACK); a.rr(33,'t0','t0','t1','addu'); a.load('t0',0,'t0')
        a.li('t1',top); a.b(5,'t0','t1',fail)

    serial = [0]
    def unique(stem):
        serial[0] += 1
        return stem+str(serial[0])

    def generation(fail):
        equal(OVERLAY,1,fail)
        a.load('t0',GEN,'t6'); a.load('t1',REQUEST_GEN,'t6')
        a.b(5,'t0','t1',fail)

    def prefix(count_offset, fail, allow_zero=False):
        # Stored prefix count is bounded before any stack access.
        a.load('t2',count_offset,'t6')
        done=unique('prefix_done')
        if allow_zero:
            a.i(11,'t1','t2',16,'sltiu');a.b(4,'t1','zero',fail)
            a.b(4,'t2','zero',done)
        else:
            a.add('t0','t2',-1);a.i(11,'t1','t0',16,'sltiu');a.b(4,'t1','zero',fail)
        a.li('t3',STACK); a.add('t4','t6',PREFIX)
        loop=unique('prefix'); a.label(loop)
        a.load('t0',0,'t3'); a.load('t1',0,'t4'); a.b(5,'t0','t1',fail)
        a.add('t3','t3',4); a.add('t4','t4',4); a.add('t2','t2',-1)
        a.b(5,'t2','zero',loop);a.label(done)

    def snapshot_capture(kind):
        # Context() established depth1..16. Remove the confirmation's return
        # slot: this prefix owns the continuation after its native08 returns.
        read(DEPTH,'t2'); a.add('t2','t2',-1); a.sw('t2',CAP_DEPTH,'t6')
        a.li('t3',STACK); a.add('t4','t6',PREFIX)
        loop=unique('capture'); done=unique('capture_done')
        a.b(4,'t2','zero',done); a.label(loop)
        a.load('t0',0,'t3'); a.sw('t0',0,'t4')
        a.add('t3','t3',4); a.add('t4','t4',4); a.add('t2','t2',-1)
        a.b(5,'t2','zero',loop); a.label(done)
        a.li('t0',kind); a.sw('t0',KIND,'t6')

    def anchor(fail):
        # An exact parent stack prefix plus a bounded first-child return binds
        # arbitrary deeper scenario execution without bypassing its commands.
        generation(fail)
        a.load('t0',CAP_DEPTH,'t6');a.add('t0','t0',1);a.load('t1',ANCHOR_DEPTH,'t6');a.b(5,'t0','t1',fail)
        prefix(ANCHOR_DEPTH,fail)
        a.load('t0',KIND,'t6');a.li('t1',COUNTER)
        counter=unique('anchor_counter');kind_done=unique('anchor_kind_done')
        a.b(4,'t0','t1',counter);a.li('t1',PLAYER);a.b(5,'t0','t1',fail)
        a.li('t5',0x80117340);a.jump(kind_done)
        a.label(counter);a.li('t5',0x80116F99);a.label(kind_done)
        a.load('t0',ANCHOR_DEPTH,'t6');a.add('t0','t0',-1);a.shift(0,'t0','t0',2)
        a.li('t1',STACK);a.rr(33,'t0','t0','t1','addu');a.load('t0',0,'t0');a.b(5,'t0','t5',fail)
        read(DEPTH,'t2'); a.add('t0','t2',-1)
        a.i(11,'t1','t0',16,'sltiu'); a.b(4,'t1','zero',fail)
        a.load('t3',ANCHOR_DEPTH,'t6')
        a.rr(43,'t0','t2','t3','sltu'); a.b(5,'t0','zero',fail)
        child=unique('anchor_child');done=unique('anchor_done')
        a.b(5,'t2','t3',child)
        read(IP); a.li('t1',0x8007402C); a.rr(43,'t0','t0','t1','sltu'); a.b(5,'t0','zero',fail)
        read(IP); a.li('t1',0x80074049); a.rr(43,'t0','t0','t1','sltu'); a.b(4,'t0','zero',fail)
        a.jump(done); a.label(child)
        a.shift(0,'t3','t3',2); a.li('t4',STACK); a.rr(33,'t3','t3','t4','addu');a.load('t0',0,'t3')
        a.li('t1',0x80074033); a.b(4,'t0','t1',done)
        a.li('t1',0x80074036); a.b(5,'t0','t1',fail)
        a.label(done)

    save('branch')
    a.load('t0',VALID,'t6'); a.b(4,'t0','zero','branch_fallback')
    a.load('t0',STAGE,'t6'); a.li('t1',3); a.b(5,'t0','t1','branch_fallback')
    anchor('branch_clear')
    # Other93 in a valid scenario descendant preserves the receipt.
    equal(IP,0x80074046,'branch_fallback'); equal(OPCODE,0x93,'branch_fallback')
    read(DEPTH); a.load('t1',ANCHOR_DEPTH,'t6'); a.b(5,'t0','t1','branch_fallback')
    a.sw('zero',VALID,'t6'); a.sw('zero',STAGE,'t6')
    read(CONDITION); a.i(12,'t0','t0',1,'andi'); a.b(4,'t0','zero','branch_fallback')
    restore()
    a.li('a1',0x80074048); a.li('at',0x80100000); a.sw('a1',-0x23B8,'at')
    a.li('v0',0xF000); a.li('v1',2); a.li('a0',0); a.jr('ra')
    a.label('branch_clear'); a.sw('zero',VALID,'t6');a.sw('zero',STAGE,'t6')
    a.label('branch_fallback'); replay('branch')

    save('raw')
    a.li('t0',0x800FE050); a.b(5,'a1','t0','raw_done')
    a.li('t0',HELD); a.b(5,'a2','t0','raw_done')
    a.load('t0',EPOCH,'t6'); a.add('t0','t0',1); a.sw('t0',EPOCH,'t6')
    a.sw('zero',EDGE_VALID,'t6')
    a.load('t1',0,'a2'); a.rr(39,'t1','t1','zero','nor')
    a.rr(36,'t1','t1','a0','and'); a.i(12,'t1','t1',0x80,'andi')
    a.b(4,'t1','zero','raw_done'); a.sw('t0',EDGE,'t6')
    a.li('t1',1); a.sw('t1',EDGE_VALID,'t6')
    a.label('raw_done'); replay('raw')

    save('poll')
    # An exact new final confirmation supersedes any previous intent, even
    # during a scenario descendant. Unknown story polls cannot retarget it.
    context(0x801174D5,0x0E,0x80116F71,'poll_other')
    a.sw('zero',VALID,'t6');a.sw('zero',STAGE,'t6')
    a.i(12,'t0','v1',0x40,'andi'); a.b(5,'t0','zero','poll_done')
    # Mirror native0E04 byte indices/address domain, not guessed capacities.
    read(0x80116180, width=1)
    a.li('t1',0x80100D2C); a.rr(33,'t0','t0','t1','addu')
    a.load('t0',0,'t0',1)
    a.li('t1',0x800FDE18); a.rr(33,'t0','t0','t1','addu')
    a.load('t0',0,'t0',1); a.b(5,'t0','zero','poll_done')
    snapshot_capture(COUNTER)
    a.load('t0',EDGE_VALID,'t6'); a.b(4,'t0','zero','poll_done')
    a.load('t0',EPOCH,'t6'); a.load('t1',EDGE,'t6'); a.b(5,'t0','t1','poll_done')
    a.load('t2',USED,'t6'); a.b(4,'t0','t2','poll_done')
    a.sw('t0',USED,'t6')
    a.load('t0',GEN,'t6'); a.sw('t0',REQUEST_GEN,'t6')
    a.li('t0',1); a.sw('t0',VALID,'t6'); a.sw('t0',STAGE,'t6')
    # Change only the native input value being processed, retaining its SW and
    # original confirm branch. Native bookkeeping before this hook has run.
    a.i(13,'t0','v1',0x20,'ori'); a.sw('t0',SAVED.index('v1')*4,'sp')
    a.jump('poll_done')
    a.label('poll_other')
    a.load('t0',VALID,'t6');a.b(4,'t0','zero','poll_done')
    a.load('t0',STAGE,'t6');a.li('t1',3);a.b(5,'t0','t1','poll_other_preparation')
    anchor('poll_clear');a.jump('poll_done')
    a.label('poll_other_preparation')
    # Native dispatch immediately preceding this handler checks preparation's
    # generation/prefix/path; only player setup can contain unrelated polls.
    a.load('t0',KIND,'t6');a.li('t1',PLAYER);a.b(4,'t0','t1','poll_done')
    a.label('poll_clear');a.sw('zero',VALID,'t6');a.sw('zero',STAGE,'t6')
    a.label('poll_done'); replay('poll')

    save('player')
    # New known confirmations always replace old intent before input gating.
    context(0x801173FB,0x21,0x801172DB,'player_other')
    read(DEPTH,'t2');a.i(11,'t0','t2',2,'sltiu');a.b(5,'t0','zero','player_other')
    a.add('t2','t2',-2);a.shift(0,'t2','t2',2);a.li('t3',STACK);a.rr(33,'t2','t2','t3','addu');a.load('t0',0,'t2')
    a.li('t1',0x801165B3);a.b(4,'t0','t1','player_outer_ok')
    a.li('t1',0x801171CD);a.b(5,'t0','t1','player_other')
    a.label('player_outer_ok')
    a.sw('zero',VALID,'t6');a.sw('zero',STAGE,'t6')
    # Preserve all native priority/cancel paths and configurable mappedinput.
    read(0x800FE030);a.li('t1',0xFFFFFF5F);a.rr(36,'t1','t0','t1','and');a.b(5,'t1','zero','player_fallback')
    a.b(4,'t0','zero','player_fallback')
    read(0x800FDE7C,'t2');a.i(12,'t0','t2',0xF000,'andi');a.b(5,'t0','zero','player_fallback')
    read(0x800FED60,width=1);a.i(12,'t0','t0',4,'andi');a.b(4,'t0','zero','player_edge')
    a.li('t1',5);a.b(4,'t2','t1','player_fallback')
    a.label('player_edge')
    a.load('t0',EDGE_VALID,'t6');a.b(4,'t0','zero','player_fallback')
    a.load('t0',EPOCH,'t6');a.load('t1',EDGE,'t6');a.b(5,'t0','t1','player_fallback')
    a.load('t2',USED,'t6');a.b(4,'t0','t2','player_fallback');a.sw('t0',USED,'t6')
    snapshot_capture(PLAYER)
    a.load('t0',GEN,'t6');a.sw('t0',REQUEST_GEN,'t6')
    a.li('t0',1);a.sw('t0',VALID,'t6');a.sw('t0',STAGE,'t6')
    restore();a.li('v0',0x5002);a.li('v1',0x20);a.jr('ra')
    a.label('player_other')
    a.load('t0',VALID,'t6');a.b(4,'t0','zero','player_fallback')
    a.load('t0',STAGE,'t6');a.li('t1',3);a.b(5,'t0','t1','player_fallback')
    anchor('player_clear');a.jump('player_fallback')
    a.label('player_clear');a.sw('zero',VALID,'t6');a.sw('zero',STAGE,'t6')
    a.label('player_fallback');restore();a.jump(0x801367E0)

    for name in ('root','restore'):
        save(name)
        a.sw('zero',VALID,'t6'); a.sw('zero',STAGE,'t6')
        a.load('t0',GEN,'t6'); a.add('t0','t0',1); a.sw('t0',GEN,'t6')
        # Also retire any raw edge before the generation boundary.
        a.load('t0',EPOCH,'t6'); a.sw('t0',USED,'t6')
        replay(name)

    save('dispatch')
    a.load('t0',VALID,'t6'); a.b(4,'t0','zero','dispatch_done')
    generation('dispatch_clear')
    a.load('t2',STAGE,'t6'); a.li('t1',3);a.b(4,'t2','t1','dispatch_stage3')
    prefix(CAP_DEPTH,'dispatch_clear',allow_zero=True)
    a.load('t2',STAGE,'t6'); read(IP)
    a.li('t1',1); a.b(4,'t2','t1','dispatch_stage1')
    a.li('t1',2); a.b(5,'t2','t1','dispatch_clear')
    a.load('t0',KIND,'t6');a.li('t1',COUNTER);a.b(4,'t0','t1','seal_counter')
    a.li('t1',PLAYER);a.b(5,'t0','t1','dispatch_clear')
    equal(IP,0x8011733F,'dispatch_clear');equal(OPCODE,7,'dispatch_clear')
    a.li('t5',0x80117340);a.jump('seal_common')
    a.label('seal_counter')
    equal(IP,0x80116F98,'dispatch_clear');equal(OPCODE,7,'dispatch_clear')
    a.li('t5',0x80116F99)
    a.label('seal_common')
    read(DEPTH); a.load('t1',CAP_DEPTH,'t6');a.b(5,'t0','t1','dispatch_clear')
    a.i(11,'t2','t0',16,'sltiu');a.b(4,'t2','zero','dispatch_clear')
    a.shift(0,'t2','t0',2);a.add('t3','t6',PREFIX);a.rr(33,'t2','t2','t3','addu');a.sw('t5',0,'t2')
    a.add('t0','t0',1);a.sw('t0',ANCHOR_DEPTH,'t6')
    a.li('t0',3);a.sw('t0',STAGE,'t6');a.jump('dispatch_done')
    a.label('dispatch_stage3'); anchor('dispatch_clear');a.jump('dispatch_done')
    a.label('dispatch_stage1')
    # Prefix has matched; remaining stack shape selects known preparation or
    # descendants of its explicitly recognized native setup calls.
    read(DEPTH,'t2');a.i(11,'t1','t2',17,'sltiu');a.b(4,'t1','zero','dispatch_clear')
    a.load('t3',CAP_DEPTH,'t6');a.rr(43,'t0','t2','t3','sltu');a.b(5,'t0','zero','dispatch_clear')
    a.load('t0',KIND,'t6');a.li('t1',PLAYER);a.b(4,'t0','t1','stage1_player')
    a.li('t1',COUNTER);a.b(5,'t0','t1','dispatch_clear')
    a.b(4,'t2','t3','counter_base')
    a.add('t0','t3',1);a.b(5,'t2','t0','dispatch_clear')
    a.shift(0,'t3','t3',2);a.li('t4',STACK);a.rr(33,'t3','t3','t4','addu');a.load('t0',0,'t3')
    a.li('t1',0x80116F71);a.b(5,'t0','t1','dispatch_clear')
    read(IP);a.li('t1',0x801174E2);a.rr(43,'t3','t0','t1','sltu');a.b(5,'t3','zero','dispatch_clear')
    a.li('t1',0x80117550);a.rr(43,'t3','t0','t1','sltu');a.b(4,'t3','zero','dispatch_clear');a.jump('dispatch_done')
    a.label('counter_base');read(IP)
    a.li('t1',0x80116F97);a.b(4,'t0','t1','dispatch_calculate')
    for index,(lo,hi)in enumerate(((0x80116F72,0x80116F74),(0x80116F8E,0x80116F97))):
        label='counter_next'+str(index)
        a.li('t1',lo);a.rr(43,'t3','t0','t1','sltu');a.b(5,'t3','zero',label)
        a.li('t1',hi);a.rr(43,'t3','t0','t1','sltu');a.b(5,'t3','zero','dispatch_done');a.label(label)
    a.jump('dispatch_clear')
    a.label('stage1_player');a.b(4,'t2','t3','player_base')
    a.shift(0,'t4','t3',2);a.li('t5',STACK);a.rr(33,'t4','t4','t5','addu');a.load('t0',0,'t4')
    a.li('t1',0x801172EF);a.b(4,'t0','t1','dispatch_done')  # real longcall preparation subtree
    a.li('t1',0x80117334);a.b(4,'t0','t1','dispatch_done')  # real shortcall setup subtree
    a.li('t1',0x801172DB);a.b(5,'t0','t1','dispatch_clear')
    a.add('t0','t3',1);a.b(5,'t2','t0','dispatch_clear')
    read(IP);a.li('t1',0x8011741A);a.rr(43,'t3','t0','t1','sltu');a.b(5,'t3','zero','dispatch_clear')
    a.li('t1',0x8011742D);a.rr(43,'t3','t0','t1','sltu');a.b(4,'t3','zero','dispatch_clear');a.jump('dispatch_done')
    a.label('player_base');read(IP)
    a.li('t1',0x8011733E);a.b(4,'t0','t1','dispatch_calculate')
    a.li('t1',0x801172DC);a.rr(43,'t3','t0','t1','sltu');a.b(5,'t3','zero','dispatch_clear')
    a.li('t1',0x8011733E);a.rr(43,'t3','t0','t1','sltu');a.b(4,'t3','zero','dispatch_clear');a.jump('dispatch_done')
    a.label('dispatch_calculate');equal(OPCODE,0x3C,'dispatch_clear')
    read(DEPTH);a.load('t1',CAP_DEPTH,'t6');a.b(5,'t0','t1','dispatch_clear')
    a.li('t0',2);a.sw('t0',STAGE,'t6');a.jump('dispatch_done')
    a.label('dispatch_clear');a.sw('zero',VALID,'t6');a.sw('zero',STAGE,'t6')
    a.label('dispatch_done');replay('dispatch')

    save('init')
    for offset in range(0,STATE_END-STATE,4): a.sw('zero',offset,'t6')
    restore(); a.li('v0',1); a.jr('ra')
    blob = a.finish(); need(len(blob)<=0x10000,'Core owner range')
    return blob,a


def contract(original,target):
    need(sha(original)==ORIGINAL_SHA,'Exact original BOOT hash required')
    need(sha(target)==MEM8_SHA,'Reviewed SetMem8 target required')
    raw,a=generate(); core=raw.ljust(65536,b'\0'); patches=[]
    for name,(address,preimage) in HOOKS.items():
        offset=2048+address-0x80030000
        need(struct.unpack_from('<II',original,offset)==preimage,'Exact '+name+' preimage')
        patches.extend([(address,preimage[0],(2<<26)|((a.labels[name]>>2)&0x3FFFFFF)),
                        (address+4,preimage[1],0)])
    address,preimage=PLAYER_HOOK
    need(struct.unpack_from('<I',original,2048+address-0x80030000)[0]==preimage,'Exact player21 table preimage')
    patches.append((address,preimage,a.labels['player']))
    return core,make_contract(target,MEM8_SHA,core,patches,ENTRY,ENTRY+len(core),
                              init_entry=a.labels['init'],metadata_ranges=[(STATE,STATE_END)])
