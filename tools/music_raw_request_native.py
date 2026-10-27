# SPDX-License-Identifier: MIT
"""Unintegrated NEW music request normalizer; metadata only, no I/O or pool.

Unlike SRW3's aligned-only bridge, NEW authenticates original unaligned tuples
and preserves sector padding/adjusted return. Immutable key excludes MAP/VM.
Input a0=issuer return PC, a1=file, a2=low-RAM destination, a3=offset,
entry sp+16=logical length. Returns v0=1 or0; every other GPR and HI/LO
preserved. Caller owns non-reentrant state and valid stack. VALID is cleared
on entry and published last; failure leaves all other state uninterpretable.
"""
import struct
from resident_loader import Asm,need
from music_raw_request import normalize,ISSUERS
VALID,KEY,RAW_OFFSET,SPAN,DEST,RESULT,PREFIX,LENGTH=0,4,24,28,32,36,40,44
STATE_SIZE=48
MEDIA_EPOCH=0x8005B938
DIRECTORY=0x800780AC
SAVED=[f't{i}' for i in range(10)]
FRAME=48

def generate(base,state,catalog,dirs,revision):
    for p,n in ((base,4),(state,STATE_SIZE)):
        need(type(p)is int and p%4==0 and 0x80200000<=p<p+n<=0x80800000,'owned aligned region')
    need(type(revision)is int and 0<revision<=0xffffffff,'nonzero revision')
    need(set(dirs)=={12,13},'exact music directories')
    dirs={f:tuple(ws) for f,ws in dirs.items()}
    need(all(len(ws)==6 and all(type(w)is int and 0<=w<=0xffffffff for w in ws) for ws in dirs.values()),'six directory words')
    rows=sorted(set(tuple(row) for row in catalog));need(0<len(rows)<=94,'bounded nonempty catalog')
    prepared=[]
    for row in rows:
        need(len(row)==3 and row[0] in (12,13),'music tuple')
        f,o,n=row
        r=normalize(next(k for k,v in ISSUERS.items()if v==f),f,0x80000000,o,n,file_size=dirs[f][1],media_epoch=0,revision=revision,tuples={row})
        need(r is not None,'catalog logical/sector bounds')
        prepared.append((f,o,n,r.span))
    a=Asm(base);a.label('entry');a.add('sp','sp',-FRAME)
    for i,r in enumerate(SAVED):a.sw(r,i*4,'sp')
    a.li('t8',state);a.sw('zero',VALID,'t8');a.li('v0',0)
    a.load('t0',FRAME+16,'sp');a.b(4,'t0','zero','done')
    a.li('t9',MEDIA_EPOCH);a.load('t1',0,'t9');a.li('t7',-1);a.b(4,'t1','t7','done')
    a.i(12,'t7','a2',3,'andi');a.b(5,'t7','zero','done')
    a.li('t7',0x80000000);a.rr(43,'t6','a2','t7','sltu');a.b(5,'t6','zero','done')
    a.li('t7',0x80200000);a.rr(43,'t6','a2','t7','sltu');a.b(4,'t6','zero','done')
    a.li('t7',12);a.b(4,'a1','t7','seq')
    a.ck('a1',13,'done');a.ck('a0',0x80034248,'done');a.jump('vab')
    for label,f,issuer in [('seq',12,0x8003420C),('vab',13,0x80034248)]:
        a.label(label)
        if f==12:a.ck('a0',issuer,'done')
        a.li('t9',DIRECTORY+24*f)
        for i,w in enumerate(dirs[f]):a.load('t6',i*4,'t9');a.ck('t6',w,'done')
        a.jump('lookup')
    a.label('lookup');a.addr('t9','catalog');a.li('t5',len(prepared));a.label('row')
    for off,r in [(0,'a1'),(4,'a3'),(8,'t0')]:
        a.load('t6',off,'t9');a.b(5,'t6',r,'next')
    a.load('t2',12,'t9');a.jump('matched')
    a.label('next');a.add('t9','t9',16);a.add('t5','t5',-1);a.b(5,'t5','zero','row');a.jump('done')
    a.label('matched');a.li('t7',0x80200000);a.rr(35,'t6','t7','a2','subu');a.rr(43,'t6','t6','t2','sltu');a.b(5,'t6','zero','done')
    a.i(12,'t3','a3',2047,'andi');a.rr(35,'t4','a3','t3','subu');a.sw('t4',RAW_OFFSET,'t8');a.sw('t2',SPAN,'t8');a.sw('a2',DEST,'t8')
    a.rr(33,'t4','a2','t3','addu');a.sw('t4',RESULT,'t8');a.sw('t3',PREFIX,'t8');a.sw('t0',LENGTH,'t8')
    a.li('t4',0x4D550000);a.rr(37,'t4','t4','a1','or');a.sw('t4',KEY,'t8');a.sw('a3',KEY+4,'t8');a.sw('t0',KEY+8,'t8');a.sw('t1',KEY+12,'t8');a.li('t4',revision);a.sw('t4',KEY+16,'t8')
    a.li('v0',1);a.sw('v0',VALID,'t8')
    a.label('done')
    for i,r in enumerate(SAVED):a.load(r,i*4,'sp')
    a.add('sp','sp',FRAME);a.jr('ra');a.data('catalog',b''.join(struct.pack('<4I',*r)for r in prepared))
    blob=a.finish();end=base+len(blob)
    need(end<=0x80800000 and not(base<state+STATE_SIZE and state<end),'code/state alias or bounds')
    return blob,a
