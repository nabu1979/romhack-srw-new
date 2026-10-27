# SPDX-License-Identifier: MIT
"""Cacheless exact-MAP postdecode patch component; no BOOT/media changes.

Always executes original decoder once. READY gates BOTH mapped input adapters
in integration (not implemented here). CRC guards trusted-original identity,
not attacker authentication. FlushCache is original BIOS thunk, not modelled
hardware success. Caller/loader owns state, code and non-reentrant entry.
"""
import struct
from resident_loader import Asm
from map_decode_cache import SOURCE,DESTINATION,PACKED_LENGTH,DECODED_LENGTH,PACKED_CRC,DECODED_CRC,CALLSITE,PREIMAGE,DELAY,NATIVE,RETURN
BASE=0x80207000;STATE=0x8021D000;STATE_BYTES=32
MAGIC=0x4D504831;KEY=0;READY=4;BUSY=8;EPOCH=12
PATCH=0x801381CC;PAIR=(0x10400008,0x30820020);FLUSH=0x8005748C
REGS=['at','v0','v1','a0','a1','a2','a3']+[f't{i}'for i in range(8)]+[f's{i}'for i in range(8)]+['t8','t9','k0','k1','gp','fp','ra']
FRAME=144;HI=120;LO=124;ELIGIBLE=128;CLAIMED=132

def generate(base=BASE,state=STATE,player_target=0x80204000,enable_epoch=False):
    if any(v&3 for v in (base,state,player_target)):raise ValueError('aligned component')
    if not 0x80200000<=base<0x80210000 or not 0x80210000<=state<=0x80800000-STATE_BYTES or not 0x80200000<=player_target<0x80210000:raise ValueError('explicit resident ownership')
    a=Asm(base)
    def save(post=False):
        for i,r in enumerate(REGS):
            if not(post and r=='ra'):a.sw(r,i*4,'sp')
        a.emit((26<<11)|16,'mfhi k0');a.emit((27<<11)|18,'mflo k1')
        a.sw('k0',HI,'sp');a.sw('k1',LO,'sp')
    def restore():
        a.load('k0',HI,'sp');a.emit((26<<21)|17,'mthi k0')
        a.load('k1',LO,'sp');a.emit((27<<21)|19,'mtlo k1')
        for i,r in enumerate(REGS):a.load(r,i*4,'sp')
    def read(addr,r='t0'):
        a.li('t6',addr);a.load(r,0,'t6')
    def write(addr,r):
        a.li('t6',addr);a.sw(r,0,'t6')
    def check(addr,value,fail):read(addr);a.ck('t0',value,fail)
    a.label('entry');a.add('sp','sp',-FRAME);save()
    if enable_epoch:
        # Every decoder entry invalidates previous generations, even an
        # ineligible/busy entry or a decoder which never returns. Saturation
        # is deliberately unusable by cache consumers; never wrap to an old key.
        read(state+EPOCH);a.li('t1',0xFFFFFFFF)
        a.b(4,'t0','t1','epoch_done');a.add('t0','t0',1)
        write(state+EPOCH,'t0');a.label('epoch_done')
    a.sw('zero',ELIGIBLE,'sp');a.sw('zero',CLAIMED,'sp');write(state+READY,'zero')
    check(state+KEY,MAGIC,'call_native');check(state+BUSY,0,'call_native')
    for reg,value in (('ra',RETURN),('a0',SOURCE),('a1',DESTINATION),('v0',SOURCE),('s0',1)):a.ck(reg,value,'call_native')
    for addr,value in ((0x80030A6C,DESTINATION),(0x80030A78,DESTINATION+DECODED_LENGTH),(0x80030A7C,0x5B30),(0x800785EC,0)):
        check(addr,value,'call_native')
    read(0x800FE2D0);a.i(12,'t0','t0',0x220,'andi');a.ck('t0',0x20,'call_native')
    read(0x8010289C);a.li('t1',1);a.b(4,'t0','t1','call_native')
    a.li('t0',1);a.sw('t0',ELIGIBLE,'sp');a.sw('t0',CLAIMED,'sp');write(state+BUSY,'t0')
    a.label('call_native');restore();a.call(NATIVE)
    a.label('post_native');save(post=True)
    a.load('t0',ELIGIBLE,'sp');a.b(4,'t0','zero','finish')
    for reg,value in (('v0',DECODED_LENGTH),('a0',SOURCE+PACKED_LENGTH),('a1',DESTINATION+DECODED_LENGTH)):a.ck(reg,value,'finish')
    for i,value in enumerate((DESTINATION,SOURCE,DESTINATION+DECODED_LENGTH,SOURCE+PACKED_LENGTH,DECODED_LENGTH)):
        check(0x80101C84+4*i,value,'finish')
    for address,length,crc in ((SOURCE,PACKED_LENGTH,PACKED_CRC),(DESTINATION,DECODED_LENGTH,DECODED_CRC)):
        a.li('a0',address);a.li('a1',length);a.call('crc32');a.ck('v0',crc,'finish')
    for i,value in enumerate(PAIR):check(PATCH+4*i,value,'finish')
    a.li('t0',(2<<26)|((player_target>>2)&0x3ffffff));write(PATCH,'t0');write(PATCH+4,'zero')
    a.label('patch_stored');a.call(FLUSH)
    a.label('flush_returned');a.li('t0',1);write(state+READY,'t0')
    a.label('finish');a.load('t0',CLAIMED,'sp');a.b(4,'t0','zero','return')
    write(state+BUSY,'zero')
    a.label('return');restore();a.add('sp','sp',FRAME);a.jr('ra')
    a.label('init');a.li('t6',state)
    for off in range(0,STATE_BYTES,4):a.sw('zero',off,'t6')
    a.li('t0',MAGIC);a.sw('t0',KEY,'t6');a.li('v0',1);a.jr('ra')
    # Slicing-by-four reflected CRC32. A word consumes four logical bytes;
    # up to three trailing bytes are handled separately, never sector padding.
    a.label('crc32');a.li('v0',-1)
    for r,l in [('t4','table0'),('t5','table1'),('t6','table2'),('t7','table3')]:a.addr(r,l)
    a.shift(2,'t8','a1',2);a.i(12,'t9','a1',3,'andi');a.b(4,'t8','zero','crc_tail')
    a.label('crc_word');a.i(35,'t0','a0',0,'lw');a.add('t8','t8',-1);a.rr(38,'v0','v0','t0','xor')
    for i,(dst,table)in enumerate([('t0','t7'),('t1','t6'),('t2','t5'),('t3','t4')]):
        if i:
            a.shift(2,dst,'v0',8*i-2);a.i(12,dst,dst,0x3FC,'andi')
        else:
            a.i(12,dst,'v0',255,'andi');a.shift(0,dst,dst,2)
        a.rr(33,dst,table,dst,'addu')
        # Next independent shift/xor is the load delay instruction.
        a.i(35,dst,dst,0,'lw')
    a.rr(38,'v0','t0','t1','xor');a.rr(38,'v0','v0','t2','xor');a.rr(38,'v0','v0','t3','xor')
    a.b(5,'t8','zero','crc_word')
    # Advancing the input in the branch delay executes for taken and final
    # iterations; counter decrement above independently fills the load delay.
    a.rows[-1]['word']=(9<<26)|(4<<21)|(4<<16)|4
    a.rows[-1]['asm']='addiu a0,a0,4 (CRC branch delay)'
    a.label('crc_tail');a.b(4,'t9','zero','crc_done');a.label('crc_byte')
    a.i(36,'t0','a0',0,'lbu');a.add('a0','a0',1);a.rr(38,'v0','v0','t0','xor')
    a.i(12,'t0','v0',255,'andi');a.shift(0,'t0','t0',2);a.rr(33,'t0','t4','t0','addu')
    a.i(35,'t0','t0',0,'lw');a.shift(2,'v0','v0',8);a.rr(38,'v0','v0','t0','xor')
    a.add('t9','t9',-1);a.b(5,'t9','zero','crc_byte')
    a.label('crc_done');a.rr(39,'v0','v0','zero','nor');a.jr('ra')
    tables=[[]]
    for n in range(256):
        for _ in range(8):n=(n>>1)^(0xEDB88320 if n&1 else 0)
        tables[0].append(n)
    for _ in range(3):tables.append([(v>>8)^tables[0][v&255]for v in tables[-1]])
    for i,table in enumerate(tables):a.data('table'+str(i),struct.pack('<256I',*table))
    blob=a.finish()
    if base+len(blob)>0x80210000:raise ValueError('resident code capacity')
    if base<=player_target<base+len(blob):raise ValueError('player target overlaps installer code')
    return blob,a
