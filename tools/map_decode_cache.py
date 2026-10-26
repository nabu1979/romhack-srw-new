# SPDX-License-Identifier: MIT
"""Experimental MAP decode-only cache generator; NOT CD read elision.

Single JAL callsite, always after the game's native read. No packed-data cache
is needed: fresh input CRC and cached pristine CRC both match fixed expected
values. Sector padding is ignored and never restored. Fixed original MAP
CRC32/content/layout guards; CRC is corruption detection, not authentication.
Conservative integrity work may cost MORE than decoding: measure, do not ship
as an optimization without evidence. No media or payload is embedded/generated.
"""
import struct
from resident_loader import Asm, need

DEFAULT_BASE = 0x80201000
STATE, STATE_END = 0x80210200, 0x80210300
DECODED, PAYLOAD_END = 0x80220000, 0x80280000
SOURCE, DESTINATION = 0x80190000, 0x80116370
PACKED_LENGTH, DECODED_LENGTH = 122135, 266448
PACKED_CRC, DECODED_CRC = 0x684C0225, 0xF1309EEE
CALLSITE, PREIMAGE, DELAY = 0x800BE858, 0x0C03715C, 0x3C048019
NATIVE, RETURN = 0x800DC570, 0x800BE860
MAGIC = 0x4D415031
KEY, VALID, BUSY = 0, 4, 8
REGS = ['at','v0','v1','a0','a1','a2','a3']+[f't{i}'for i in range(8)]+[f's{i}'for i in range(8)]+['t8','t9','k0','k1','gp','fp','ra']
FRAME = 128
# Actual original decoder for exact known MAP: independent model evidence.
OUTPUT_REGS = {'at':0x80100000,'v0':0x410D0,'v1':0x80155440,
               'a0':0x801ADD17,'a1':0x80157440,'a2':0,'a3':0x1500,
               't0':0x10,'t1':0xFF,'t2':0xFF}
BOOKKEEPING = [DESTINATION,SOURCE,DESTINATION+DECODED_LENGTH,
               SOURCE+PACKED_LENGTH,DECODED_LENGTH]


def generate(base=DEFAULT_BASE):
    need(0x80200000<=base<0x80210000 and base%4==0,'Declared resident code window')
    a=Asm(base)
    def save(post=False):
        for i,r in enumerate(REGS):
            if not(post and r=='ra'):a.sw(r,4*i,'sp')
    def restore():
        for i,r in enumerate(REGS):a.load(r,4*i,'sp')
    def read(address,r='t0'):
        a.li('t7',address);a.load(r,0,'t7')
    def state(off,r):
        a.li('t7',STATE);a.sw(r,off,'t7')
    def guard(address,value,fail):
        read(address);a.ck('t0',value,fail)
    def crc(address,length):
        a.li('a0',address);a.li('a1',length);a.call('crc32')
    def copy(src,dst,n,label):
        need(n%4==0,'Aligned copy')
        blocks,tail=divmod(n,32)
        a.li('t0',src);a.li('t1',dst)
        registers=['t3','t4','t5','t6','t7','t8','t9','a2']
        if blocks:
            a.li('t2',blocks);a.label(label)
            for i,r in enumerate(registers):a.i(35,r,'t0',i*4,'lw')
            for i,r in enumerate(registers):a.sw(r,i*4,'t1')
            a.add('t0','t0',32);a.add('t1','t1',32);a.add('t2','t2',-1)
            a.b(5,'t2','zero',label)
        # Tail length is fixed at generation time. One nop protects the
        # single-word case; multi-word loads are mutually independent.
        for i in range(tail//4):a.i(35,registers[i],'t0',i*4,'lw')
        if tail==4:a.nop()
        for i in range(tail//4):a.sw(registers[i],i*4,'t1')
    a.label('entry');a.add('sp','sp',-FRAME);save()
    for r,v in [('ra',RETURN),('a0',SOURCE),('a1',DESTINATION),('v0',SOURCE),('s0',1)]:
        a.ck(r,v,'fallback_unowned')
    guard(STATE+KEY,MAGIC,'fallback_unowned')
    guard(STATE+BUSY,0,'fallback_unowned')
    guard(0x80030A6C,DESTINATION,'fallback_unowned')
    guard(0x80030A78,DESTINATION+DECODED_LENGTH,'fallback_unowned')
    guard(0x80030A7C,0x5B30,'fallback_unowned')
    guard(0x800785EC,0,'fallback_unowned')
    read(0x800FE2D0);a.i(12,'t0','t0',0x220,'andi');a.ck('t0',0x20,'fallback_unowned')
    read(0x8010289C);a.li('t1',1);a.b(4,'t0','t1','fallback_unowned')
    a.li('t0',1);state(BUSY,'t0')
    # Full known logical input guard; neither return pointer nor sector count
    # is treated as proof of input bytes. Padding beyond EOF is not compared.
    crc(SOURCE,PACKED_LENGTH);a.ck('v0',PACKED_CRC,'invalidate_fallback')
    guard(STATE+VALID,1,'miss')
    crc(DECODED,DECODED_LENGTH);a.ck('v0',DECODED_CRC,'miss')
    a.label('hit');copy(DECODED,DESTINATION,DECODED_LENGTH,'restore_decoded')
    a.li('t7',0x80101C84)
    for i,v in enumerate(BOOKKEEPING):a.li('t0',v);a.sw('t0',i*4,'t7')
    state(BUSY,'zero');restore()
    for r,v in OUTPUT_REGS.items():a.li(r,v)
    a.add('sp','sp',FRAME);a.jr('ra')
    a.label('miss');state(VALID,'zero');restore()
    a.label('native_call');a.call(NATIVE);a.label('native_return');save(post=True)
    a.ck('v0',DECODED_LENGTH,'return_native')
    a.ck('a0',SOURCE+PACKED_LENGTH,'return_native')
    a.ck('a1',DESTINATION+DECODED_LENGTH,'return_native')
    for i,v in enumerate(BOOKKEEPING):guard(0x80101C84+4*i,v,'return_native')
    # Capture before caller execution; the stored image is fully CRC-checked
    # against the fixed known output below before publishing valid.
    copy(DESTINATION,DECODED,DECODED_LENGTH,'capture_decoded')
    # Recheck the stored image, not merely the source of the copy.
    crc(DECODED,DECODED_LENGTH);a.ck('v0',DECODED_CRC,'return_native')
    a.li('t0',1);state(VALID,'t0');a.label('published')
    a.label('return_native');state(BUSY,'zero');restore();a.add('sp','sp',FRAME);a.jr('ra')
    a.label('invalidate_fallback');state(VALID,'zero');state(BUSY,'zero')
    a.label('fallback_unowned');restore();a.add('sp','sp',FRAME);a.jump(NATIVE)
    a.label('init');a.add('sp','sp',-FRAME);save();a.li('t7',STATE)
    for i in range(0,STATE_END-STATE,4):a.sw('zero',i,'t7')
    a.li('t0',MAGIC);a.sw('t0',KEY,'t7');restore();a.add('sp','sp',FRAME);a.li('v0',1);a.jr('ra')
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
    blob=a.finish();need(base+len(blob)<=0x80210000,'Core append exceeds ownership')
    return blob,a
