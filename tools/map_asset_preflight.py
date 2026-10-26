# SPDX-License-Identifier: MIT
"""Unintegrated, non-reentrant known-original MAP asset preflight.

Fixed standalone test ownership only, NOT a resident-loader allocation. Caller
must serialize native decoder use and own source/context for the entire call.
CRC is a corruption/mismatch check on trusted original bytes, not authentication.
No hook, descriptor, GPU, queue, unit or task writes. v0=1 publishes VALID last;
v0=0 falls back before a presentation lease. Invalid payloads are not consumable.
"""
import struct
from resident_loader import Asm
ENTRY=0x80500000
STATE=0x80510000
PACKED=0x80511000
DECODED=0x80516000
SOURCE=0x80178000
PREFIX=18691
PREFIX_CRC=0xd491568d
NATIVE=0x800DC570
GLOBALS=0x80101C84
# index, packed offset/bytes, decoded bytes, decoded CRC
GROUPS=((0,4,15434,28800,0xe8a1bebb),(1,15442,590,2048,0xcd549eaf),
        (2,16036,868,8192,0x3b97f7c2),(3,16908,630,2048,0x1041ee73),
        (7,18405,286,2048,0xeac9f740))
DECODED_BYTES=sum(g[3] for g in GROUPS)
# STATE+0 valid,+4 busy,+8 saved return,+12..31 saved decoder globals.

def generate(packed_capacity=0x5000, decoded_capacity=0xb000, *,
             base=ENTRY, state=STATE, packed=PACKED, decoded=DECODED,
             end=0x80522000):
    # Explicit builder parameters; defaults retain the standalone diagnostic.
    # Final integration must also exclude all other resident owners.
    ENTRY,STATE,PACKED,DECODED=base,state,packed,decoded
    if any(x&3 for x in (base,state,packed,decoded,end)):
        raise ValueError('aligned ownership')
    if not 0x80200000<=base<state or not state+32<=packed<decoded<end<=0x80800000:
        raise ValueError('ordered bounded highRAM ownership')
    if not PREFIX<=packed_capacity<=DECODED-PACKED:raise ValueError('packed capacity/overlap')
    if not DECODED_BYTES<=decoded_capacity<=end-DECODED:raise ValueError('decoded capacity/owner')
    if any(off+n>PREFIX for _,off,n,_,_ in GROUPS):raise ValueError('packed group bounds')
    a=Asm(ENTRY)
    def read(addr,r='t0'):
        a.li('t6',addr);a.load(r,0,'t6')
    def write(addr,r):
        a.li('t6',addr);a.sw(r,0,'t6')
    def crc(addr,n,expected):
        a.li('a0',addr);a.li('a1',n);a.call('crc');a.ck('v0',expected,'fail')
    read(STATE+4);a.b(5,'t0','zero','busy')
    write(STATE,'zero');write(STATE+8,'ra')
    a.li('t0',1);write(STATE+4,'t0')
    for i in range(5):read(GLOBALS+i*4);write(STATE+12+i*4,'t0')
    a.ck('a0',SOURCE,'fail')
    a.li('t0',PREFIX);a.rr(43,'t0','a1','t0','sltu');a.b(5,'t0','zero','fail')
    a.li('t0',SOURCE);a.li('t1',PACKED);a.li('t2',PREFIX)
    a.label('copy');a.load('t3',0,'t0',1);a.i(40,'t3','t1',0,'sb')
    a.add('t0','t0',1);a.add('t1','t1',1);a.add('t2','t2',-1);a.b(5,'t2','zero','copy')
    crc(PACKED,PREFIX,PREFIX_CRC)
    dst=DECODED
    for idx,off,n,size,checksum in GROUPS:
        a.li('a0',PACKED+off);a.li('a1',dst);a.label('decode'+str(idx));a.call(NATIVE)
        a.ck('v0',size,'fail');a.ck('a0',PACKED+off+n,'fail');a.ck('a1',dst+size,'fail')
        for i,value in enumerate((dst,PACKED+off,dst+size,PACKED+off+n,size)):
            read(GLOBALS+4*i);a.ck('t0',value,'fail')
        crc(dst,size,checksum);dst+=size
    a.li('v0',1);a.jump('restore')
    a.label('fail');a.li('v0',0)
    a.label('restore')
    for i in range(5):read(STATE+12+i*4);write(GLOBALS+i*4,'t0')
    write(STATE+4,'zero');write(STATE,'v0');read(STATE+8,'ra');a.jr('ra')
    a.label('busy');a.li('v0',0);a.jr('ra')
    # Bytewise table CRC permits packed groups with unaligned starts.
    a.label('crc');a.li('v0',-1);a.addr('t4','table');a.label('crc_loop')
    a.load('t0',0,'a0',1);a.rr(38,'t0','v0','t0','xor');a.i(12,'t0','t0',255,'andi')
    a.shift(0,'t0','t0',2);a.rr(33,'t0','t4','t0','addu');a.load('t0',0,'t0')
    a.shift(2,'v0','v0',8);a.rr(38,'v0','v0','t0','xor')
    a.add('a0','a0',1);a.add('a1','a1',-1);a.b(5,'a1','zero','crc_loop')
    a.rr(39,'v0','v0','zero','nor');a.jr('ra')
    table=[]
    for n in range(256):
        for _ in range(8):n=(n>>1)^(0xedb88320 if n&1 else 0)
        table.append(n)
    a.data('table',struct.pack('<256I',*table))
    blob=a.finish()
    if ENTRY+len(blob)>STATE:raise ValueError('code overlap')
    return blob,a
