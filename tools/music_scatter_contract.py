# SPDX-License-Identifier: MIT
"""Separate NEW music scatter proposal; never relaxes BOM scatter v1.

Exact accepted v007 core + bounded additional code, explicit small metadata,
and a 5MiB unpublished payload arena. Payload is NOT initialized or exposed:
caller init must leave every pool entry invalid/unreferenced before hooks.
Pure manifest/copy validation, not an executable loader or hardware proof.
"""
import hashlib,zlib
BASE=0x80200000
CORE_SIZE=0x10000
LEGACY_SHA='b6037bcce6d0c3d563c894a380be61cc00654c443b834bbde72c86b36257bba5'
OLD_ZERO=(0x80210000,0x8023D000)
EXT_BASE=0x8023D000
EXT_MAX=0x4000
METADATA_BASE=0x80250000
METADATA_MAX=0x10000
PAYLOAD=(0x80300000,0x80800000)
RAM_END=0x80800000
CHUNK_MAX=0x8000
SCHEMA='new-music-scatter-proposal-v1'
MUSIC_SITES=(0x80034204,0x80034240)
ORIGINAL_READ_JAL=0x0C00CAA3
PUBLICATION='All code copied and CRC verified; old init and metadata init succeed; pool VALID/refs zero; then exact hook publication'

def require(ok,msg):
 if not ok:raise ValueError(msg)
def checksum(b):return dict(sha256=hashlib.sha256(b).hexdigest(),crc32=zlib.crc32(b))
def _geometry(extension_bytes,metadata_bytes):
 require(type(extension_bytes)is int and 0<extension_bytes<=EXT_MAX and extension_bytes%2048==0,'BIOS CD sector-aligned extension')
 require(type(metadata_bytes)is int and 0<metadata_bytes<=METADATA_MAX and metadata_bytes%4==0,'exact required metadata bound')
 spans=[(BASE,BASE+CORE_SIZE),OLD_ZERO,(EXT_BASE,EXT_BASE+extension_bytes),(METADATA_BASE,METADATA_BASE+metadata_bytes),PAYLOAD]
 require(all(BASE<=a<b<=RAM_END and a%4==b%4==0 for a,b in spans),'8MiB owned ranges')
 require(all(a[1]<=b[0]for a,b in zip(spans,spans[1:])),'legacy/code/metadata/payload nonalias')
 return spans

def build(core,extension,*,metadata_bytes):
 require(type(core)is bytes and len(core)==CORE_SIZE and checksum(core)['sha256']==LEGACY_SHA,'exact accepted v007 core')
 require(type(extension)is bytes,'extension bytes');_geometry(len(extension),metadata_bytes)
 image=core+extension;extents=[]
 for name,off,dst,b in [('legacy_core',0,BASE,core),('music_extension',CORE_SIZE,EXT_BASE,extension)]:extents.append(dict(name=name,file_offset=off,destination=dst,size=len(b),**checksum(b)))
 chunks=[]
 for e in extents:
  for local in range(0,e['size'],CHUNK_MAX):
   off=e['file_offset']+local;size=min(CHUNK_MAX,e['size']-local)
   chunks.append(dict(file_offset=off,destination=e['destination']+local,size=size,crc32=zlib.crc32(image[off:off+size])))
 md=[METADATA_BASE,METADATA_BASE+metadata_bytes]
 m=dict(schema=SCHEMA,executable_loader=False,production_supported=False,file_size=len(image),file_sha256=checksum(image)['sha256'],file_crc32=zlib.crc32(image),legacy_core_sha256=LEGACY_SHA,code_extents=extents,chunks=chunks,old_zero=list(OLD_ZERO),metadata=md,payload=list(PAYLOAD),zero_ranges=[list(OLD_ZERO),md],no_zero_ranges=[list(PAYLOAD)],payload_initialization='uninitialized_unpublished',publication_rule=PUBLICATION)
 validate(m,image);return m

def validate_geometry(m):
 """Strict duplicated metadata validation for loader generation without bytes.
 Must follow validate(m,image) at build time; CRC alone is not authentication.
 """
 require(m.get('schema')==SCHEMA and m.get('executable_loader')is False and m.get('production_supported')is False,'exact proposal schema')
 e=m['code_extents'];require(len(e)==2,'exactly two code extents')
 require((e[0]['name'],e[0]['file_offset'],e[0]['destination'],e[0]['size'],e[0]['sha256'])==('legacy_core',0,BASE,CORE_SIZE,LEGACY_SHA),'immutable v007 extent')
 require((e[1]['name'],e[1]['file_offset'],e[1]['destination'])==('music_extension',CORE_SIZE,EXT_BASE),'music extent placement')
 md=m['metadata'];require(len(md)==2 and md[0]==METADATA_BASE,'metadata fixed base')
 _geometry(e[1]['size'],md[1]-md[0])
 require(m['file_size']==CORE_SIZE+e[1]['size'] and m['legacy_core_sha256']==LEGACY_SHA,'file size/legacy identity')
 require(m['old_zero']==list(OLD_ZERO) and m['payload']==list(PAYLOAD),'old window and fixed5MiB pool')
 require(m['zero_ranges']==[list(OLD_ZERO),md] and m['no_zero_ranges']==[list(PAYLOAD)],'zero only old state and required new metadata')
 require(m['payload_initialization']=='uninitialized_unpublished' and m['publication_rule']==PUBLICATION,'unpublished payload contract')
 require(type(m['file_crc32'])is int and 0<=m['file_crc32']<=0xffffffff,'file CRC')
 require(isinstance(m['file_sha256'],str) and len(m['file_sha256'])==64,'file SHA')
 chunks=m['chunks'];require(len(chunks)==3,'exactly three chunks');i=0
 for extent in e:
  require(type(extent['crc32'])is int and 0<=extent['crc32']<=0xffffffff,'extent CRC')
  for local in range(0,extent['size'],CHUNK_MAX):
   x=chunks[i];size=min(CHUNK_MAX,extent['size']-local)
   require((x['file_offset'],x['destination'],x['size'])==(extent['file_offset']+local,extent['destination']+local,size),'chunk geometry')
   require(type(x['crc32'])is int and 0<=x['crc32']<=0xffffffff,'chunk CRC');i+=1
 require(e[1]['crc32']==chunks[2]['crc32'],'extension chunk/extent CRC')
 return e

def validate(m,image):
 e=validate_geometry(m)
 require(type(image)is bytes and len(image)==m['file_size'] and checksum(image)==dict(sha256=m['file_sha256'],crc32=m['file_crc32']),'full file identity')
 for x in e:
  b=image[x['file_offset']:x['file_offset']+x['size']]
  require(checksum(b)==dict(sha256=x['sha256'],crc32=x['crc32']),'extent identity')
 for x in m['chunks']:require(zlib.crc32(image[x['file_offset']:x['file_offset']+x['size']])==x['crc32'],'chunk identity')
 return True

def validate_hook_contract(m,patches,legacy_patches,reader_entry,init_entry):
 """legacy_patches must come from the independently built exact v007 contract.
 Target BOOT preimage/whole-file verification remains resident_loader's job.
 """
 e=validate_geometry(m);lo,hi=EXT_BASE,EXT_BASE+e[1]['size']
 require(all(type(p)is int and p%4==0 and lo<=p<hi for p in (reader_entry,init_entry)),'new reader/init in extension')
 old=[tuple(x)for x in legacy_patches];actual=[tuple(x)for x in patches]
 require(len(old)==13 and len({p[0]for p in old})==13 and not set(MUSIC_SITES)&{p[0]for p in old},'trusted exact13 legacy patch baseline')
 expected=old+[(p,ORIGINAL_READ_JAL,0x0c000000|((reader_entry>>2)&0x3ffffff))for p in MUSIC_SITES]
 require(sorted(actual)==sorted(expected),'only two music JAL additions; every old hook unchanged')
 return True

def copy_and_initialize_model(m,image,memory):
 validate(m,image);out=dict(memory)
 for x in m['chunks']:
  b=image[x['file_offset']:x['file_offset']+x['size']];out.update((x['destination']+i,v)for i,v in enumerate(b))
 for x in m['code_extents']:
  require(checksum(bytes(out[x['destination']+i]for i in range(x['size'])))==dict(sha256=x['sha256'],crc32=x['crc32']),'copied extent CRC/SHA')
 for lo,hi in m['zero_ranges']:out.update((p,0)for p in range(lo,hi))
 return out

def bind_loader_contract(c,legacy_patches,reader_entry):
 """Validate exact music schema and duplicated loader fields; no mutation.
 Target identity (including separately authenticated BGM table edits) is the
 writer's responsibility, not an exemption from original-body checks here.
 """
 m=c['scatter_manifest'];e=validate_geometry(m)
 require((c['aux_base'],c['reserved_end'],c['aux_size'],c['aux_sha256'],c['aux_crc'])==(BASE,BASE+CORE_SIZE,m['file_size'],m['file_sha256'],m['file_crc32']),'loader image identity')
 expected=[dict(offset=x['file_offset'],destination=x['destination'],size=x['size'],crc=x['crc32'])for x in m['chunks']]
 require(c['chunks']==expected,'loader chunks exact')
 require([tuple(x)for x in c.get('metadata_ranges',[])]==[(0x80210000,0x80220000)],'old metadata ownership')
 require([tuple(x)for x in c.get('data_ranges',[])]==[(0x80220000,OLD_ZERO[1]),tuple(m['metadata']),PAYLOAD],'exact old data/new metadata/payload ownership')
 validate_hook_contract(m,c['patches'],legacy_patches,reader_entry,c['init_entry'])
 return e
