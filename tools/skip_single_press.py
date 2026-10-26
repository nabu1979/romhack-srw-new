# SPDX-License-Identifier: MIT
"""Fail-closed single-press prototype for ONE observed battle confirmation.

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

    save('branch')
    a.load('t2',VALID,'t6'); a.sw('zero',VALID,'t6')  # consume even on mismatch
    a.b(4,'t2','zero','branch_fallback')
    a.load('t0',GEN,'t6'); a.load('t1',REQUEST_GEN,'t6')
    a.b(5,'t0','t1','branch_fallback')
    a.load('t0',STAGE,'t6'); a.li('t1',3); a.b(5,'t0','t1','branch_fallback')
    context(0x80074046,0x93,0x80116F99,'branch_fallback')
    read(CONDITION); a.i(12,'t0','t0',1,'andi'); a.b(4,'t0','zero','branch_fallback')
    restore()
    a.li('a1',0x80074048); a.li('at',0x80100000); a.sw('a1',-0x23B8,'at')
    a.li('v0',0xF000); a.li('v1',2); a.li('a0',0); a.jr('ra')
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
    # Every use of this native poll invalidates a prior request, not just this UI.
    a.sw('zero',VALID,'t6')
    context(0x801174D5,0x0E,0x80116F71,'poll_done')
    a.i(12,'t0','v1',0x40,'andi'); a.b(5,'t0','zero','poll_done')
    # Mirror native0E04 byte indices/address domain, not guessed capacities.
    read(0x80116180, width=1)
    a.li('t1',0x80100D2C); a.rr(33,'t0','t0','t1','addu')
    a.load('t0',0,'t0',1)
    a.li('t1',0x800FDE18); a.rr(33,'t0','t0','t1','addu')
    a.load('t0',0,'t0',1); a.b(5,'t0','zero','poll_done')
    a.load('t0',EDGE_VALID,'t6'); a.b(4,'t0','zero','poll_done')
    a.load('t0',EPOCH,'t6'); a.load('t1',EDGE,'t6'); a.b(5,'t0','t1','poll_done')
    a.load('t2',USED,'t6'); a.b(4,'t0','t2','poll_done')
    a.sw('t0',USED,'t6')
    a.load('t0',GEN,'t6'); a.sw('t0',REQUEST_GEN,'t6')
    a.li('t0',1); a.sw('t0',VALID,'t6'); a.sw('t0',STAGE,'t6')
    # Change only the native input value being processed, retaining its SW and
    # original confirm branch. Native bookkeeping before this hook has run.
    a.i(13,'t0','v1',0x20,'ori'); a.sw('t0',SAVED.index('v1')*4,'sp')
    a.label('poll_done'); replay('poll')

    for name in ('root','restore'):
        save(name)
        a.sw('zero',VALID,'t6'); a.sw('zero',STAGE,'t6')
        a.load('t0',GEN,'t6'); a.add('t0','t0',1); a.sw('t0',GEN,'t6')
        # Also retire any raw edge before the generation boundary.
        a.load('t0',EPOCH,'t6'); a.sw('t0',USED,'t6')
        replay(name)

    save('dispatch')
    a.load('t0',VALID,'t6'); a.b(4,'t0','zero','dispatch_done')
    equal(OVERLAY,1,'dispatch_clear')
    a.load('t0',GEN,'t6'); a.load('t1',REQUEST_GEN,'t6'); a.b(5,'t0','t1','dispatch_clear')
    a.load('t2',STAGE,'t6'); read(IP)
    a.li('t1',1); a.b(4,'t2','t1','dispatch_stage1')
    a.li('t1',2); a.b(4,'t2','t1','dispatch_stage2')
    a.li('t1',3); a.b(5,'t2','t1','dispatch_clear')
    # Animation prelude only; any native08 returning to caller clears pending.
    a.li('t1',0x8007402C); a.rr(43,'t3','t0','t1','sltu'); a.b(5,'t3','zero','dispatch_clear')
    a.li('t1',0x80074049); a.rr(43,'t3','t0','t1','sltu'); a.b(4,'t3','zero','dispatch_clear')
    a.jump('dispatch_done')
    a.label('dispatch_stage2')
    # Before CALL07, top stack is its outer caller, not its future return.
    equal(IP,0x80116F98,'dispatch_clear'); equal(OPCODE,0x07,'dispatch_clear')
    a.li('t0',3); a.sw('t0',STAGE,'t6'); a.jump('dispatch_done')
    a.label('dispatch_stage1')
    a.li('t1',0x80116F97); a.b(4,'t0','t1','dispatch_calculate')
    # Three exact intervals cover choice0 close/waits and its known continuation.
    for index, (lo,hi) in enumerate(((0x801174E2,0x80117550),
                                    (0x80116F72,0x80116F74),
                                    (0x80116F8E,0x80116F97))):
        label='dispatch_range_next'+str(index)
        a.li('t1',lo); a.rr(43,'t3','t0','t1','sltu'); a.b(5,'t3','zero',label)
        a.li('t1',hi); a.rr(43,'t3','t0','t1','sltu'); a.b(5,'t3','zero','dispatch_done')
        a.label(label)
    a.jump('dispatch_clear')
    a.label('dispatch_calculate')
    equal(OPCODE,0x3C,'dispatch_clear'); a.li('t0',2); a.sw('t0',STAGE,'t6')
    a.jump('dispatch_done')
    a.label('dispatch_clear'); a.sw('zero',VALID,'t6'); a.sw('zero',STAGE,'t6')
    a.label('dispatch_done'); replay('dispatch')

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
    return core,make_contract(target,MEM8_SHA,core,patches,ENTRY,ENTRY+len(core),
                              init_entry=a.labels['init'],metadata_ranges=[(STATE,STATE_END)])
