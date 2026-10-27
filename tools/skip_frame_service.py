# SPDX-License-Identifier: MIT
"""Native pre-enqueue lifecycle service, not a completion/IRQ simulation.

Exact main DrawSync(0) call is retained once. Active display phases run only
AFTER its successful return and BEFORE native VSync/CLUT/OT producers.
The VM owns admission and terminal-result consumption. Every service rechecks
full receipt, controller owner and original result/resource integrity. No VM
advance, commit, queue cancellation or GPU completion is fabricated here.
"""
from resident_loader import Asm,need
import skip_presentation_controller as c
import skip_single_press_v2 as receipt
from mapped_prompt_receipt_bridge import BRIDGE_REQUEST_SEQ
CALLSITE=0x80031B84;PREIMAGE=0x0C0147CA;DELAY=0x00002021
DRAW_SYNC=0x80051F28;RETURN=0x80031B8C
POST_REGS=['at','v0','v1']+[f'a{i}'for i in range(4)]+[f't{i}'for i in range(10)]+[f's{i}'for i in range(8)]+['k0','k1','gp','fp']
FRAME=144;HI=120;LO=124;INPUT=128

def generate(base,controller_state,owner_entry,integrity_entry,controller_entry,frame_address=0x800FE024):
    need(all(p%4==0 and 0x80200000<=p<0x80800000 for p in(base,controller_state,owner_entry,integrity_entry,controller_entry)),'owned bindings')
    need(len(POST_REGS)==29,'frame layout')
    a=Asm(base);a.label('entry');a.add('sp','sp',-FRAME);a.sw('ra',0,'sp');a.sw('a0',INPUT,'sp')
    a.call(DRAW_SYNC)
    for i,r in enumerate(POST_REGS):a.sw(r,4+4*i,'sp')
    a.emit((8<<11)|16,'mfhi t0');a.sw('t0',HI,'sp');a.emit((8<<11)|18,'mflo t0');a.sw('t0',LO,'sp')
    a.b(5,'v0','zero','restore') # original unsuccessful fence is never completion
    a.load('t0',INPUT,'sp');a.b(5,'t0','zero','restore')
    a.load('t0',0,'sp');a.ck('t0',RETURN,'restore')
    a.call('service')
    a.label('restore');a.load('t0',HI,'sp');a.emit((8<<21)|17,'mthi t0')
    a.load('t0',LO,'sp');a.emit((8<<21)|19,'mtlo t0')
    for i,r in enumerate(POST_REGS):a.load(r,4+4*i,'sp')
    a.load('ra',0,'sp');a.add('sp','sp',FRAME);a.jr('ra')
    def read(p,r='t0'):a.li('t7',p);a.load(r,0,'t7')
    a.label('service');a.add('sp','sp',-16);a.sw('ra',0,'sp')
    read(controller_state+c.PHASE);a.add('t1','t0',-1);a.i(11,'t1','t1',5,'sltiu');a.b(4,'t1','zero','done')
    # Only ACQUIRE..NORMAL_FRAME are active; IDLE/terminal/FAULT are transparent.
    read(controller_state+c.RESULT);a.b(5,'t0','zero','fault')
    a.call(owner_entry);a.ck('v0',1,'fault')
    for local,native in ((c.GEN,receipt.GEN),(c.SEQ,BRIDGE_REQUEST_SEQ)):
        read(controller_state+local);read(receipt.STATE+native,'t1');a.b(5,'t0','t1','fault')
    a.call(integrity_entry);a.ck('v0',1,'fault')
    read(receipt.STATE+receipt.GEN,'a0');read(receipt.STATE+BRIDGE_REQUEST_SEQ,'a1');read(frame_address,'a2')
    a.call(controller_entry)
    a.b(4,'v0','zero','done');a.li('t0',1);a.b(4,'v0','t0','done');a.li('t0',-1);a.b(4,'v0','t0','done')
    a.label('fault');a.li('t7',controller_state);a.li('t0',c.FAULT);a.sw('t0',c.PHASE,'t7')
    a.label('done');a.load('ra',0,'sp');a.add('sp','sp',16);a.jr('ra')
    raw=a.finish();need(base+len(raw)<=0x80210000,'resident capacity')
    return raw,a
