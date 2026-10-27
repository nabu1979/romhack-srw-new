# SPDX-License-Identifier: MIT
"""UNLINKED post-display resource seal; not a token, commit or GPU service.

Caller authenticates successful GEN/SEQ/VM ownership, restored controller/CPU/GPU
lease, original code identities and serialized access. Lease saved fields and
preflight packed copy must remain immutable under that owner. SOURCE readability
and authenticated packed contents are the existing preflight contract, not a
new reader/decode attempt. This helper never touches GPU or original game memory.
"""
from resident_loader import Asm
from map_display_lease import OFFSETS, STATE_BYTES as LEASE_BYTES
from map_asset_preflight import SOURCE, PREFIX
from map_presentation_resource_guard import EXPECTED_POINTERS
STATE_BYTES=144
# Compare original bindings against the lease's pre-acquire snapshot, not current
# values supplied as their own expected values. Mutable UI/actors are excluded.
BINDINGS=((0x80116328,4),(0x80100E38,4),(0x801160F8,8),
          (0x80116178,4),(0x800843D8,4),(0x80081FC8,4),
          (0x80080DB0,3),(0x800851AC,8),(0x80079BC4,8))
SEALED=((0x801160F0,8,4),(0x80101C98,120,12))

def generate(base,state,normal_admit_entry,*,lease_state,asset_state,packed_ptr,
             old_pool=0x80069504,palette_base=0x80065504,
             palette_destination=0x80061504,source=SOURCE,prefix=PREFIX):
    if (old_pool,palette_base,palette_destination)!=EXPECTED_POINTERS:raise ValueError('exact original binding profile')
    if source!=SOURCE or prefix!=PREFIX:raise ValueError('exact authenticated source prefix')
    ptrs=(base,state,normal_admit_entry,lease_state,asset_state,packed_ptr)
    if any(type(p)is not int or p&3 or not 0x80200000<=p<0x80800000 for p in ptrs):raise ValueError('aligned highRAM owners')
    spans=((state,state+STATE_BYTES),(lease_state,lease_state+LEASE_BYTES),
           (asset_state,asset_state+32),(packed_ptr,packed_ptr+PREFIX))
    if any(y>0x80800000 for x,y in spans)or any(x<q and p<y for i,(x,y)in enumerate(spans)for p,q in spans[i+1:]):raise ValueError('data alias/bounds')
    a=Asm(base)
    def read(p,r='t0'):a.li('t7',p);a.load(r,0,'t7')
    def write(p,r):a.li('t7',p);a.sw(r,0,'t7')
    def eq(p,v):read(p);a.ck('t0',v,'reject')
    def enter(name):
        a.label(name);a.add('sp','sp',-24);a.sw('ra',0,'sp')
        for i in range(4):a.sw('a'+str(i),4+4*i,'sp')
    def compare(p,q,n,label):
        a.li('t0',p);a.li('t1',q);a.li('t2',n);a.label(label)
        a.load('t3',0,'t0',1);a.load('t4',0,'t1',1);a.b(5,'t3','t4','reject')
        a.add('t0','t0',1);a.add('t1','t1',1);a.add('t2','t2',-1);a.b(5,'t2','zero',label)
    def common(tag):
        eq(lease_state,0);eq(lease_state+4,0);eq(asset_state,1);eq(asset_state+4,0)
        a.li('a0',old_pool);a.li('a1',palette_base);a.li('a2',palette_destination)
        read(lease_state+OFFSETS[0x800851AC]+4,'a3');a.call(normal_admit_entry);a.ck('v0',1,'reject')
        for i,(p,n)in enumerate(BINDINGS):compare(p,lease_state+OFFSETS[p],n,tag+'bind'+str(i))
        compare(source,packed_ptr,prefix,tag+'source')
    enter('capture');write(state,'zero');common('capture')
    for p,n,off in SEALED:
        for i in range(0,n,4):read(p+i);write(state+off+i,'t0')
    a.li('t0',1);write(state,'t0');a.li('v0',1);a.jump('return')
    enter('check');eq(state,1);common('check')
    for i,(p,n,off)in enumerate(SEALED):compare(p,state+off,n,'sealed'+str(i))
    a.li('v0',1);a.jump('return')
    a.label('reject');a.li('v0',0)
    a.label('return');a.load('ra',0,'sp')
    for i in range(4):a.load('a'+str(i),4+4*i,'sp')
    a.add('sp','sp',24);a.jr('ra')
    a.label('clear');a.li('t7',state);a.sw('zero',0,'t7');a.li('v0',1);a.jr('ra')
    blob=a.finish();end=base+len(blob)
    if end>0x80800000 or any(base<q and p<end for p,q in spans):raise ValueError('actual code/data alias')
    if base<=normal_admit_entry<end or any(p<=normal_admit_entry<q for p,q in spans):raise ValueError('normal guard entry alias')
    return blob,a
