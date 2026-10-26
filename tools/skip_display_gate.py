# SPDX-License-Identifier: MIT
"""Unintegrated opcode93 gate; completion must come from real display controller.

No input hooks, native computation/commit calls or GPU work. Every entry checks
anchored battle receipt; active ownership loss freezes its controller rather
than falling back after resource mutation. Integrity callback must validate the
sealed result/units/resources during an active lease, not fabricate success.
"""
from resident_loader import Asm
from skip_core import IP,OPCODE,DEPTH,STACK,OVERLAY,CONDITION
import skip_single_press_v2 as receipt
import skip_presentation_controller as controller
from mapped_prompt_receipt_bridge import BRIDGE_REQUEST_SEQ
SAVED=['at','v0','v1','a0','a1','a2','a3']+[f't{i}'for i in range(10)]+['ra']

def generate(base,controller_state,controller_entry,integrity_entry,frame_address):
    for p in(base,controller_state,controller_entry,integrity_entry):
        if p&3 or not 0x80200000<=p<0x80800000:raise ValueError('explicit highRAM bindings')
    if frame_address&3 or not 0x80030000<=frame_address<0x80200000:raise ValueError('native frame binding')
    a=Asm(base);a.add('sp','sp',-80)
    for i,r in enumerate(SAVED):a.sw(r,i*4,'sp')
    def read(p,r='t0'):a.li('t7',p);a.load(r,0,'t7')
    def equal(p,v):read(p);a.ck('t0',v,'invalid')
    def restore():
        for i,r in enumerate(SAVED):a.load(r,i*4,'sp')
        a.add('sp','sp',80)
    equal(OVERLAY,1);equal(IP,0x80074046);equal(OPCODE,0x93)
    equal(receipt.STATE+receipt.VALID,1);equal(receipt.STATE+receipt.STAGE,3)
    read(receipt.STATE+receipt.GEN);read(receipt.STATE+receipt.REQUEST_GEN,'t1');a.b(5,'t0','t1','invalid')
    read(receipt.STATE+BRIDGE_REQUEST_SEQ);a.b(4,'t0','zero','invalid')
    read(CONDITION);a.i(12,'t0','t0',1,'andi');a.b(4,'t0','zero','invalid')
    read(receipt.STATE+receipt.ANCHOR_DEPTH,'t2');a.add('t0','t2',-1);a.i(11,'t0','t0',16,'sltiu');a.b(4,'t0','zero','invalid')
    read(DEPTH);a.b(5,'t0','t2','invalid')
    read(receipt.STATE+receipt.CAP_DEPTH);a.add('t0','t0',1);a.b(5,'t0','t2','invalid')
    a.li('t3',STACK);a.li('t4',receipt.STATE+receipt.PREFIX)
    a.label('prefix');a.load('t0',0,'t3');a.load('t1',0,'t4');a.b(5,'t0','t1','invalid')
    a.add('t3','t3',4);a.add('t4','t4',4);a.add('t2','t2',-1);a.b(5,'t2','zero','prefix')
    # t0 is final native parent return, already compared with stored prefix.
    read(receipt.STATE+receipt.KIND,'t1');a.li('t2',receipt.COUNTER);a.b(4,'t1','t2','counter')
    a.ck('t1',receipt.PLAYER,'invalid');a.ck('t0',0x80117340,'invalid');a.jump('valid')
    a.label('counter');a.ck('t0',0x80116F99,'invalid')
    a.label('valid');read(controller_state+controller.PHASE)
    a.b(4,'t0','zero','service');a.li('t1',controller.CONSUMED);a.b(4,'t0','t1','service')
    # Active lease must keep the exact controller generation/request owner.
    read(controller_state+controller.GEN);read(receipt.STATE+receipt.GEN,'t1');a.b(5,'t0','t1','freeze')
    read(controller_state+controller.SEQ);read(receipt.STATE+BRIDGE_REQUEST_SEQ,'t1');a.b(5,'t0','t1','freeze')
    a.call(integrity_entry);a.ck('v0',1,'freeze')
    a.label('service')
    read(receipt.STATE+receipt.GEN,'a0');read(receipt.STATE+BRIDGE_REQUEST_SEQ,'a1');read(frame_address,'a2')
    a.call(controller_entry)
    a.li('t0',1);a.b(4,'v0','t0','complete')
    a.li('t0',-1);a.b(4,'v0','t0','clean_reject')
    a.b(4,'v0','zero','wait');a.jump('freeze')
    a.label('invalid');read(controller_state+controller.PHASE)
    a.b(4,'t0','zero','fallback');a.li('t1',controller.CONSUMED);a.b(4,'t0','t1','fallback')
    a.label('freeze');a.li('t7',controller_state);a.li('t0',controller.FAULT);a.sw('t0',controller.PHASE,'t7')
    a.label('wait');restore();a.li('v0',0);a.jr('ra')
    a.label('clean_reject')
    a.li('t7',receipt.STATE);a.sw('zero',receipt.VALID,'t7');a.sw('zero',receipt.STAGE,'t7')
    a.label('fallback');restore()
    for w in receipt.HOOKS['branch'][1]:a.emit(w,'native93 preimage')
    a.jump(receipt.HOOKS['branch'][0]+8)
    a.label('complete')
    a.li('t7',receipt.STATE);a.sw('zero',receipt.VALID,'t7');a.sw('zero',receipt.STAGE,'t7')
    restore();a.li('a1',0x80074048);a.li('at',0x80100000);a.sw('a1',-0x23B8,'at')
    a.li('v0',0xF000);a.li('v1',2);a.li('a0',0);a.jr('ra')
    blob=a.finish()
    if base+len(blob)>0x80800000 or any(base<=p<base+len(blob) for p in(controller_state,controller_entry,integrity_entry)):raise ValueError('code alias')
    return blob,a
