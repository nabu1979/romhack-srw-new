# SPDX-License-Identifier: MIT
"""Scoped graphics-op20 branch candidate; no asset/script mutation.
Not integrated: exact episode/task/source guards precede the original scene3
preparation. Any mismatch tail-calls the untouched native handler.
"""
from resident_loader import Asm,need
HOOK=0x800FCFAC
ORIGINAL=0x800EDB60
SITE=0x801901A2
TARGET=0x801901E1
TICKS=0x801028B0
SAVED=('v0','a0','a1','t0','t1','t4','t7','ra')
FRAME=32
# CRCs bind the complete original first-episode scenario and animation script.
SOURCES=((0x801E0000,7473,0x2D0290AA),(0x80190000,2673,0xA44CB232))

GUARDS=(
 (0x8010289C,2,4),(0x8007253C,0x80072540,4),
 (0x800FDC48,0x80073DAE,4),(0x800FDC4C,0x7F,4),
 (0x800FDCF4,2,4),(0x800FDCA8,0x800736BE,4),(0x800FDCAC,0x801E1BA6,4),
 (0x800FDC6E,0x200,2),(0x80101750,12,4),(0x800FEC0F,1,1),
 (0x80116328,0x80069504,4),(0x80069504,0x80A00700,4),(0x80069508,0x07000001,4),
 (0x800FE004,0x7FFF0100,4),
 (0x80101CB0,2,4),(0x80101CB4,0x1000,4),(0x80101CB8,0x65D,4),(0x80101CBC,0,4),(0x80101CC0,0,4),(0x80101CC4,0x80190000,4))

def generate(base,crc_entry,guards=GUARDS):
    need(base%4==0 and crc_entry%4==0,'Aligned code entries')
    a=Asm(base);a.label('entry');a.add('sp','sp',-FRAME)
    for i,r in enumerate(SAVED):a.sw(r,4*i,'sp')
    for r,v in (('a0',0x80069504),('a1',SITE),('a2',12),('ra',0x800E8EAC)):
        a.ck(r,v,'fallback')
    for address,value,width in guards:
        need(0x80030000<=address<0x80200000 and width in(1,2,4) and address%width==0,'Guard read bounds')
        a.li('t0',address)
        if width==2:a.i(37,'t1','t0',0,'lhu');a.nop()
        else:a.load('t1',0,'t0',width)
        a.ck('t1',value,'fallback')
    # Original scene3 wait20 must span at least one native callback/frame.
    # Runner advances TICKS times per callback; only1..19 are admitted.
    a.li('t0',TICKS);a.load('t1',0,'t0',1);a.add('t1','t1',-1)
    a.i(11,'t1','t1',19,'sltiu');a.b(4,'t1','zero','fallback')
    for address,size,expected in SOURCES:
        a.li('a0',address);a.li('a1',size);a.call(crc_entry);a.ck('v0',expected,'fallback')
    # Only v0 differs from the entry ABI on the authenticated branch.
    a.li('t0',TARGET);a.sw('t0',0,'sp')
    for i,r in enumerate(SAVED):a.load(r,4*i,'sp')
    a.add('sp','sp',FRAME);a.jr('ra')
    a.label('fallback')
    for i,r in enumerate(SAVED):a.load(r,4*i,'sp')
    a.add('sp','sp',FRAME);a.jump(ORIGINAL)
    return a.finish(),a
