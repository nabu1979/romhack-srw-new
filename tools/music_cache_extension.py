# SPDX-License-Identifier: MIT
"""Selected SRW3 pool adapted to NEW's two synchronous partial music reads.
Immutable v007 core; no BOM hooks; unverified native-device candidate.
"""
import struct
import skip_full_resident as legacy
import skip_component_layout as layout
import music_scatter_contract as scatter
import music_raw_pool as pool
import music_raw_request_native as request
import music_raw_reader as reader
import music_cd_spu_idle as idle
from resident_loader import Asm,need,sha,make_contract,MEM8_SHA
BASE=scatter.EXT_BASE;CAPACITY=0x4000
META=scatter.METADATA_BASE;PLAN=META+0xC20;BUSY=PLAN+request.STATE_SIZE
END=(BUSY+4+15)&~15

def old_patches(m):
 c=m['components'];p=[]
 sites=[(legacy.old.HOOKS['branch'],c['display_gate']['base'])]
 sites +=[(legacy.old.HOOKS[n],c['postcommit_dispatch']['labels'][n])for n in ('dispatch','root','restore')]
 sites +=[(legacy.adapter.HOOKS['counter'],c['mapped_adapter']['labels']['counter'])]
 for (address,pre),entry in sites:p.extend(((address,pre[0],0x08000000|((entry>>2)&0x3ffffff)),(address+4,pre[1],0)))
 for module,name in ((legacy.post,'postdecode'),(legacy.frame_service,'frame_service')):
  p.append((module.CALLSITE,module.PREIMAGE,0x0c000000|((c[name]['labels']['entry']>>2)&0x3ffffff)))
 p.append((legacy.voltes.HOOK,legacy.voltes.ORIGINAL,c['voltes_scene2_cut']['labels']['entry']))
 return p

def cold_init(base,old_init,pool_init):
 a=Asm(base);a.label('init');a.add('sp','sp',-24);a.sw('ra',16,'sp')
 a.call(old_init);a.ck('v0',1,'done')
 a.li('t0',META);a.li('t1',END);a.label('zero');a.sw('zero',0,'t0');a.add('t0','t0',4);a.b(5,'t0','t1','zero')
 a.call(pool_init)
 a.label('done');a.load('ra',16,'sp');a.add('sp','sp',24);a.jr('ra');return a.finish(),a

def generate(catalog,dirs,revision):
 core,old=legacy.generate();need(sha(core)==scatter.LEGACY_SHA,'immutable accepted v007')
 ext=bytearray(CAPACITY);cursor=BASE;parts={}
 def add(name,b,labels):
  nonlocal cursor
  need(cursor+len(b)<=BASE+CAPACITY,'music code capacity')
  ext[cursor-BASE:cursor-BASE+len(b)]=b
  parts[name]=dict(base=cursor,bytes=len(b),sha256=sha(b),labels=dict(labels));cursor=(cursor+len(b)+15)&~15
 p=pool.emit(cursor,META,scatter.PAYLOAD[0]);add('pool',p['code'],p['entries'])
 b,a=request.generate(cursor,PLAN,catalog,dirs,revision);add('request',b,a.labels)
 b,a=idle.generate(cursor);add('idle',b,a.labels)
 b,a=reader.generate(cursor,BUSY,PLAN,parts['request']['labels']['entry'],p['entries'],parts['idle']['labels']['entry']);add('reader',b,a.labels)
 b,a=cold_init(cursor,old['init_entry'],p['entries']['init']);add('init',b,a.labels)
 # BIOS CD file reads require 2048-byte units, including the final extent.
 # Preserve instructions; explicit zero tail is owned, copied and CRC checked.
 used=cursor-BASE;stored=(used+2047)&~2047
 need(stored<=CAPACITY,"sector padded music code capacity")
 ext=bytes(ext[:stored]);image=core+ext;sm=scatter.build(core,ext,metadata_bytes=END-META)
 spans=list(old['spans'])+[dict(name='music:'+n,start=x['base'],end=x['base']+x['bytes'])for n,x in parts.items()]
 spans +=[dict(name='music_metadata',start=META,end=END),dict(name='music_payload',start=scatter.PAYLOAD[0],end=scatter.PAYLOAD[1])]
 spans.sort(key=lambda x:x['start'])
 need(all(layout.CODE<=x['start']<x['end']<=0x80800000 and x['start']%4==0 for x in spans),'owned aligned spans')
 need(all(a['end']<=b['start']for a,b in zip(spans,spans[1:])),'all legacy/new spans disjoint')
 return image,dict(status='UNVERIFIED_MUSIC_RAW_CANDIDATE',legacy_core_sha256=sha(core),legacy_layout=old,extension_components=parts,scatter_manifest=sm,init_entry=parts['init']['labels']['init'],reader_entry=parts['reader']['labels']['entry'],extension_used_bytes=used,extension_stored_bytes=len(ext),extension_padding_bytes=len(ext)-used,image_sha256=sha(image),spans=spans,catalog=[list(x)for x in catalog],directory_words={str(k):list(v)for k,v in dirs.items()},revision=revision)

def contract(original,target,map_bytes,catalog,dirs,revision,target_profile=None):
 baseline=bytearray(original);baseline[0x22f0]=8
 _,oc,om=legacy.contract(original,bytes(baseline),map_bytes)
 image,m=generate(catalog,dirs,revision)
 need(oc['patches']==old_patches(om),'independent old13 hook agreement')
 patches=oc['patches']+[(p,scatter.ORIGINAL_READ_JAL,0x0c000000|((m['reader_entry']>>2)&0x3ffffff))for p in scatter.MUSIC_SITES]
 c=make_contract(target,MEM8_SHA if target_profile is None else sha(target),image,patches,layout.CODE,layout.CODE_END,init_entry=m['init_entry'],metadata_ranges=[(layout.CODE_END,0x80220000)],data_ranges=[(0x80220000,layout.END),(META,END),scatter.PAYLOAD],scatter_manifest=m['scatter_manifest'],target_profile=target_profile)
 c['music_reader_entry']=m['reader_entry'];scatter.bind_loader_contract(c,old_patches(om),m['reader_entry'])
 return image,c,m

def validate_loader(c):
 core,m=legacy.generate();need(sha(core)==scatter.LEGACY_SHA,'old core identity')
 return scatter.bind_loader_contract(c,old_patches(m),c['music_reader_entry'])
