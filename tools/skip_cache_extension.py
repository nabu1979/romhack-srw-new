# SPDX-License-Identifier: MIT
"""Unverified scatter-loaded fixed BOM cache extension; legacy v007 core immutable.
No media/asset bytes embedded. Exact MAP BSS-call wrapper installs only after legacy MAP decoder validation.
"""
import struct,zlib
import skip_full_resident as legacy
import skip_component_layout as layout
import map_postdecode_hook as post
import skip_single_press_v2 as old
import bom_raw_cache as cache
import bom_cd_idle_guard as guard
import resident_scatter_contract as scatter
from resident_loader import Asm,need,sha,make_contract,MEM8_SHA
BASE=0x8023D000;CAPACITY=0x2000
META=BASE+CAPACITY;GUARD=META;CACHE=META+0x20
PAYLOAD=META+0x100;END=PAYLOAD+cache.SIZE
BSS_SITE=0x800BE860;BSS_WORD=0x0C00C8BD;BSS_NATIVE=0x800322F4
BOM_SITE=0x8014F090;BOM_WORD=0x0c00ca86;BOM_DELAY=0x3c05801b
LEGACY_SHA='b6037bcce6d0c3d563c894a380be61cc00654c443b834bbde72c86b36257bba5'

def map_wrapper(base,old_entry,target,ready):
    a=Asm(base)
    regs=['at','v0','v1','a0','a1','a2','a3']+[f't{i}'for i in range(8)]+[f's{i}'for i in range(8)]+['t8','t9','k0','k1','gp','fp','ra']
    def save(after=False):
        for i,r in enumerate(regs):
            if not(after and r=='ra'):a.sw(r,i*4,'sp')
        a.emit((26<<11)|16,'mfhi k0');a.emit((27<<11)|18,'mflo k1');a.sw('k0',120,'sp');a.sw('k1',124,'sp')
    def restore():
        a.load('k0',120,'sp');a.emit((26<<21)|17,'mthi k0');a.load('k1',124,'sp');a.emit((27<<21)|19,'mtlo k1')
        for i,r in enumerate(regs):a.load(r,i*4,'sp')
    a.label('entry');a.add('sp','sp',-144);save();restore();a.call(old_entry)
    a.label('after_legacy');save(after=True)
    a.li('t6',ready);a.load('t0',0,'t6');a.ck('t0',1,'done')
    # READY is published only by the exact-original full MAP CRC installer.
    # Do not patch unknown/new overlay bytes or publish another display READY.
    a.li('t6',BOM_SITE);a.load('t0',0,'t6');a.ck('t0',BOM_WORD,'done')
    a.load('t0',4,'t6');a.ck('t0',BOM_DELAY,'done')
    a.li('t0',0x0c000000|((target>>2)&0x3ffffff));a.sw('t0',0,'t6');a.call(post.FLUSH)
    a.label('done');restore();a.add('sp','sp',144);a.jr('ra')
    return a.finish(),a

def reset_bridges(base,reset,targets):
    a=Asm(base)
    for name in ('root','restore'):
        a.label(name);a.add('sp','sp',-24);a.sw('ra',16,'sp');a.call(reset)
        a.load('ra',16,'sp');a.add('sp','sp',24);a.jump(targets[name])
    return a.finish(),a

def cold_init(base,original_init):
    a=Asm(base);a.label('init');a.add('sp','sp',-24);a.sw('ra',16,'sp')
    a.call(original_init);a.ck('v0',1,'done')
    a.li('t0',META);a.li('t1',END);a.label('zero');a.sw('zero',0,'t0');a.add('t0','t0',4);a.b(5,'t0','t1','zero')
    a.li('v0',1);a.label('done');a.load('ra',16,'sp');a.add('sp','sp',24);a.jr('ra')
    return a.finish(),a

def generate():
    core,original=legacy.generate();need(sha(core)==LEGACY_SHA,'Exact accepted v007 code remains immutable')
    c=original['components'];blob=bytearray(CAPACITY);cursor=BASE;components={}
    def add(name,result):
        nonlocal cursor
        b,a=result;need(a.base==cursor and cursor+len(b)<=BASE+CAPACITY,'Bounded extension capacity')
        blob[cursor-BASE:cursor-BASE+len(b)]=b
        components[name]={'base':cursor,'bytes':len(b),'sha256':sha(b),'labels':dict(a.labels)}
        cursor=(cursor+len(b)+15)&~15;return a
    ga=add('bom_idle_guard',guard.generate(cursor,GUARD))
    ca=add('bom_raw_cache',cache.generate(cursor,c['postdecode']['labels']['crc32'],ga.labels['acquire'],ga.labels['release'],state=CACHE,payload=PAYLOAD))
    ma=add('bom_map_installer',map_wrapper(cursor,BSS_NATIVE,ca.labels['entry'],original['ready_address']))
    ra=add('bom_reset_bridges',reset_bridges(cursor,ca.labels['reset'],{n:c['postcommit_dispatch']['labels'][n]for n in ('root','restore')}))
    ia=add('bom_cold_init',cold_init(cursor,original['init_entry']))
    image=core+bytes(blob);manifest=scatter.build(core,bytes(blob),metadata_bytes=0x100,payload_bytes=cache.SIZE)
    spans=list(original['spans'])+[dict(name='extension:'+name,start=v['base'],end=v['base']+v['bytes'])for name,v in components.items()]
    spans += [dict(name='bom_metadata',start=META,end=PAYLOAD),dict(name='bom_payload',start=PAYLOAD,end=END)]
    spans.sort(key=lambda x:x['start'])
    need(all(a['end']<=b['start']for a,b in zip(spans,spans[1:])),'All old/new spans disjoint')
    m={'status':'UNVERIFIED_SCATTER_BOM_CACHE_CANDIDATE','legacy_core_sha256':sha(core),'image_sha256':sha(image),
       'legacy_layout':original,'extension_components':components,'scatter_manifest':manifest,'init_entry':ia.labels['init'],
       'extension_used_bytes':cursor-BASE,'extension_capacity':CAPACITY,'spans':spans,'root_entry':ra.labels['root'],
       'restore_entry':ra.labels['restore'],'map_bss_entry':ma.labels['entry'],'runtime_map_hook':BOM_SITE,
       'limits':['Native CD/MMIO boundaries modeled, no physical CD or new gameplay acceptance','Only file0x25 from original2B07 issuer; other requests original','Raw read cache does not modify native64KiBcopy or SPU/events/death processing']}
    return image,m

def contract(original,target,map_bytes):
    _,old_contract,old_manifest=legacy.contract(original,target,map_bytes)
    image,m=generate();need(m['legacy_core_sha256']==old_manifest['code_sha256'],'Legacy contract identity')
    need(struct.unpack_from('<II',map_bytes,BOM_SITE-0x80116370)==(BOM_WORD,BOM_DELAY),'Exact native BOM read/delay')
    replacements={old.HOOKS['root'][0]:0x08000000|((m['root_entry']>>2)&0x3ffffff),old.HOOKS['restore'][0]:0x08000000|((m['restore_entry']>>2)&0x3ffffff)}
    patches=[(p,before,replacements.get(p,after))for p,before,after in old_contract['patches']]
    need(struct.unpack_from('<II',original,2048+BSS_SITE-0x80030000)==(BSS_WORD,0),'Exact MAP BSS call/delay')
    patches.append((BSS_SITE,BSS_WORD,0x0c000000|((m['map_bss_entry']>>2)&0x3ffffff)))
    result=make_contract(target,MEM8_SHA,image,patches,layout.CODE,layout.CODE_END,init_entry=m['init_entry'],
        metadata_ranges=[(layout.CODE_END,0x80220000)],data_ranges=[(0x80220000,layout.END),(META,END)],scatter_manifest=m['scatter_manifest'])
    return image,result,m
