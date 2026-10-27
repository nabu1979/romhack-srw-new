# SPDX-License-Identifier: MIT
"""Linked normal-MAP read-only admission/live guards, not runtime proof.

admit(a0=original pool,a1=palette source,a2=dest,a3=opaque old texture)
checks original ownership/empty tasks, then shared_live. shared_live takes no
arguments and can run while the owned display pool/texture source is installed.
Both return boolean v0; clobber v1,t0..t9, preserve args/saved registers/SP/RA.
No stores, calls, completion simulation, or native flag modifications.
"""
from resident_loader import Asm,need
from map_presentation_resource_guard import CALLBACKS,NATIVE_ROOT,EXPECTED_POINTERS
GRID=0x80164FC0
DESCRIPTORS=0x801627C0
CLUT=0x80166FC0
TERRAIN_POINTERS=(0x8016B9E0,0x801673C0)
UNIT_POINTERS=(0x8015FC68,0x8015F7E8,0x8015F368,0x8015EEE8)

def clut_profile():
    out={}
    for b in range(2):
        for i in range(96):out[b*256+i]=((494+9*b+i//16)<<6)|(i%16)
        for j in range(6):
            for k in range(8):out[b*256+128+16*j+k]=((500+9*b+(8*j+k)//16)<<6)|((8*j+k)%16)
    return out

def generate(base,terrain_packet_pointers=TERRAIN_POINTERS):
    need(base%4==0 and 0x80200000<=base<0x80800000,'owned code')
    need(tuple(terrain_packet_pointers)==TERRAIN_POINTERS,'Exact native terrain initializer profile')
    a=Asm(base);serial=[0]
    def label(s):serial[0]+=1;return s+str(serial[0])
    def load(r,off,reg,width=4):
        if width==2:a.i(37,r,reg,off,'lhu');a.nop()
        else:a.load(r,off,reg,width)
    def read(p,r='t0',width=4):a.li('t7',p);load(r,0,'t7',width)
    def eq(p,v,width=4):read(p,width=width);a.ck('t0',v,'reject')
    def mask(p,m,wanted=0):read(p);a.li('t1',m);a.rr(36,'t0','t0','t1','and');a.ck('t0',wanted,'reject')
    def pair(p,y):eq(p,y<<16);eq(p+4,(240<<16)|320)
    def either(p):
        read(p);ok=label('rect');a.b(4,'t0','zero',ok);a.ck('t0',240<<16,'reject');a.label(ok);eq(p+4,(240<<16)|320)
    def desc():
        # t0 halfword. Both flip banks are fully checked, so no lookup needed.
        a.shift(2,'t1','t0',12);a.i(12,'t1','t1',7,'andi');a.i(11,'t1','t1',6,'sltiu');a.b(4,'t1','zero','reject')
        done=label('desc');a.i(12,'t1','t0',0x8000,'andi');a.b(4,'t1','zero',done)
        a.i(12,'t1','t0',0x0800,'andi');a.b(5,'t1','zero','reject');a.label(done)
    a.label('admit')
    for reg,v in zip(('a0','a1','a2'),EXPECTED_POINTERS):a.ck(reg,v,'reject')
    for p,reg in((0x80116328,'a0'),(0x80100E38,'a1'),(0x800FEBA8,'a2'),(0x800851B0,'a3')):
        read(p);a.b(5,'t0',reg,'reject')
    eq(0x800FEB9C,0)
    a.li('t2',EXPECTED_POINTERS[0]);a.li('t3',96);a.label('old_tasks')
    a.load('t0',0,'t2');a.shift(2,'t0','t0',31);a.b(5,'t0','zero','reject')
    for off in(0xF0,0xF4):a.load('t0',off,'t2');a.b(5,'t0','zero','reject')
    a.add('t2','t2',256);a.add('t3','t3',-1);a.b(5,'t3','zero','old_tasks')
    a.label('shared_live')
    eq(0x80030A68,NATIVE_ROOT);eq(0x80100E38,EXPECTED_POINTERS[1]);eq(0x800FEBA8,EXPECTED_POINTERS[2]);eq(0x80116178,EXPECTED_POINTERS[1])
    for i in range(16):
        if i in (5,8,10):continue
        eq(0x80115EAC+4*i,CALLBACKS.get(i,0))
    # Native background/text callback5: either fully inactive or the reviewed
    # record0 two-sprite profile. Keep it running; never clear its active flag.
    read(0x80115EC0);slot5done=label('slot5done');a.b(4,'t0','zero',slot5done)
    a.ck('t0',0x800DAB20,'reject')
    for i in range(1,4):mask(0x800F83E4+i*0x11E4,1)
    read(0x800F83E4);a.i(12,'t0','t0',1,'andi');a.b(4,'t0','zero',slot5done)
    for p,v in ((0x800F83E4,0x008B0005),(0x800F83E8,0x79C0008F),(0x800F83EC,0x0000010B)):
        eq(p,v)
    eq(0x800F95C0,16,2);eq(0x800F95C2,16,2)
    eq(0x800612A4,1024,2);eq(0x800612A6,512,2)
    a.label(slot5done)
    # Known window callback may remain installed with every window inactive.
    read(0x80115ECC);slot8done=label('slot8');a.b(4,'t0','zero',slot8done)
    a.ck('t0',0x800BC05C,'reject');eq(0x80103548,0x8006F504)
    for bank in range(2):
        for window in range(2):mask(0x8006F504+bank*0x588+window*0x48+0x4F4,1<<27)
    a.label(slot8done)
    # MAP palette mode1 rebuilds all4000B itself; callback10 is legitimately absent.
    read(0x80115ED4);slot10present=label('slot10present');slot10done=label('slot10done')
    a.b(5,'t0','zero',slot10present);mask(0x801576CC,0xC0000000,0x40000000);a.jump(slot10done)
    a.label(slot10present);a.ck('t0',0x800EAB14,'reject');a.label(slot10done)
    mask(0x801576CC,0x22000001,1);mask(0x801598C0,2,2);mask(0x800FECA0,8);mask(0x800FE2D0,0x12)
    # Exact reviewed animation profile, not arbitrary descriptor acceptance.
    # Native counters are left live; no animation flag or source data is changed.
    def bytes_equal(p,values):
        for i,value in enumerate(values):eq(p+i,value,1)
    def counter(p,upper):
        read(p,width=1);a.i(11,'t0','t0',upper,'sltiu');a.b(4,'t0','zero','reject')
    def animation_entry(bit,name):
        read(0x801576CC);a.li('t1',bit);a.rr(36,'t0','t0','t1','and')
        done=label(name);a.b(4,'t0','zero',done);return done
    move_done=animation_entry(0x04000000,'move_done')
    mask(0x801576CC,0x1F0,0x190);eq(0x80122ACC,0x80123454)
    bytes_equal(0x80159BC8,(0,255));bytes_equal(0x80123454,(1,140,1,5,15,1,139))
    bytes_equal(0x801598B0,(0,1,2,3,255,255));counter(0x8015CF4C,75)
    a.label(move_done)
    palette_done=animation_entry(0x08000000,'palette_done')
    eq(0x80122AD0,0x801234E1);bytes_equal(0x80159860,(1,5,255))
    bytes_equal(0x801234E1+5,(1,16,5,16,2));bytes_equal(0x801234E1+25,(2,29,5,16,10))
    bytes_equal(0x801598B0,(0,1,2,3,255,255))
    counter(0x80159B94+1,80);counter(0x80159B94+5,80)
    a.label(palette_done)
    for i,y in enumerate((0,240)):
        pair(0x80115DCC+92*i,y);eq(0x80115DCC+92*i+8,y<<16);pair(0x80115E84+20*i,y)
        for off in(16,17,18):eq(0x80115E84+20*i+off,0,1)
    read(0x800FE334);a.i(11,'t0','t0',2,'sltiu');a.b(4,'t0','zero','reject')
    either(0x800612B0);either(0x8006130C)
    for off in(16,17,18):eq(0x8006130C+off,0,1)
    eq(0x8005B88C,0);eq(0x800612A0,0,1);eq(0x800851AC,0xB)
    eq(0x80079BC4,(8<<16)|322);eq(0x80079BC8,(240<<16)|60)
    for p,v in((0x801576E0,GRID),(0x801576E4,DESCRIPTORS),(0x801576EC,CLUT)):eq(p,v)
    for i in range(6):eq(0x801576F0+2*i,0x19+i,2)
    # Compact read-only expected (byteoffset,value) table, patched local address.
    a.label('table_address_patch');a.li('t2',0x12345678)
    a.li('t3',288);a.li('t6',CLUT);a.label('clut_loop')
    load('t4',0,'t2');a.shift(2,'t0','t4',16);a.rr(33,'t0','t0','t6','addu')
    load('t0',0,'t0',2);a.i(12,'t4','t4',0xFFFF,'andi');a.b(5,'t0','t4','reject')
    a.add('t2','t2',4);a.add('t3','t3',-1);a.b(5,'t3','zero','clut_loop')
    for i,p in enumerate(terrain_packet_pointers):eq(0x8015851C+4*i,p)
    eq(0x8015995C,0x1F,2);eq(0x80159960,0x1E,2)
    # Native terrain packets: both banks,3 SPRT16 records per22x17cell.
    for bank,p in enumerate(TERRAIN_POINTERS):
        a.li('t2',p);a.li('t3',22*17*3);loop=label('terrain_packets');a.label(loop)
        load('t0',3,'t2',1);a.ck('t0',3,'reject')
        load('t0',7,'t2',1);a.i(12,'t0','t0',0xFD,'andi');a.ck('t0',0x7D,'reject')
        a.add('t2','t2',16);a.add('t3','t3',-1);a.b(5,'t3','zero',loop)
    for bank,p in enumerate(UNIT_POINTERS):
        eq(0x80159B64+4*bank,p);a.li('t2',p);a.li('t3',0);loop=label('unit_packets');a.label(loop)
        load('t0',14,'t2',2)
        if bank<2:
            a.shift(2,'t1','t3',4);a.shift(0,'t1','t1',6);a.add('t1','t1',489<<6)
            a.i(12,'t4','t3',15,'andi');a.rr(37,'t1','t1','t4','or')
        else:a.li('t1',(499<<6)|2)
        a.b(5,'t0','t1','reject');load('t0',3,'t2',1);a.ck('t0',3,'reject')
        load('t0',7,'t2',1);a.i(12,'t0','t0',0xFD,'andi');a.ck('t0',0x7D,'reject')
        a.add('t2','t2',16);a.add('t3','t3',1);a.i(11,'t0','t3',72,'sltiu');a.b(5,'t0','zero',loop)
    # Native inclusive map boundaries: xlo=D7,ylo=D8,xhi=D9,yhi=DA.
    for p in range(0x801576D7,0x801576DB):
        read(p,width=1);a.i(11,'t0','t0',64,'sltiu');a.b(4,'t0','zero','reject')
    for lo,hi in((0x801576D7,0x801576D9),(0x801576D8,0x801576DA)):
        read(lo,'t0',1);read(hi,'t1',1);a.rr(43,'t0','t1','t0','sltu');a.b(5,'t0','zero','reject')
    # Native terrain80124FCC/80125018 uses signed LB for scroll coordinates.
    # Signed bounds checks below admit border cells without indexing GRID.
    def scroll(p,r):
        read(p,r,1);a.shift(0,r,r,24);a.shift(3,r,r,24)
    scroll(0x80101880,'t3');a.add('t5','t3',16);a.add('t3','t3',-1)
    a.label('row');scroll(0x80101878,'t2');a.add('t4','t2',21);a.add('t2','t2',-1)
    a.label('cell')
    for reg,lo,hi in(('t2',0x801576D7,0x801576D9),('t3',0x801576D8,0x801576DA)):
        read(lo,width=1);a.rr(42,'t1',reg,'t0','slt');a.b(5,'t1','zero','border')
        read(hi,width=1);a.rr(42,'t1','t0',reg,'slt');a.b(5,'t1','zero','border')
    a.shift(0,'t6','t3',7);a.shift(0,'t0','t2',1);a.rr(33,'t6','t6','t0','addu');a.li('t7',GRID);a.rr(33,'t6','t6','t7','addu');load('t0',0,'t6',2)
    a.i(12,'t0','t0',0x7FFF,'andi');a.shift(0,'t6','t0',1);a.rr(33,'t6','t6','t0','addu');a.shift(0,'t6','t6',1)
    a.li('t7',DESCRIPTORS);a.rr(33,'t6','t6','t7','addu');a.li('t1',GRID-6);a.rr(43,'t0','t1','t6','sltu');a.b(5,'t0','zero','reject')
    for off in(0,2,4):load('t0',off,'t6',2);desc()
    a.b(4,'zero','zero','cell_done');a.label('border');read(0x801576DE,width=2);desc()
    a.label('cell_done');a.add('t2','t2',1);a.b(5,'t2','t4','cell')
    a.add('t3','t3',1);a.b(5,'t3','t5','row')
    a.li('v0',1);a.jr('ra');a.label('reject');a.li('v0',0);a.jr('ra')
    a.label('clut_expected_table')
    for index,value in clut_profile().items():a.emit(((index*2)<<16)|value,'readonly CLUT profile')
    a.label('code_end')
    raw=bytearray(a.finish())
    import struct
    off=a.labels['table_address_patch']-base;addr=a.labels['clut_expected_table']
    # a.li emits lui/ori for this nontrivial placeholder; no relocation outsideblob.
    struct.pack_into('<II',raw,off,0x3C0A0000|(addr>>16),0x354A0000|(addr&0xFFFF))
    need(base+len(raw)<=0x80800000,'codebound');return bytes(raw),a
