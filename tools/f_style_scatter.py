# SPDX-License-Identifier: MIT
"""Explicit v014 expanded display/prepared-input extent; old schemas unchanged.

Private F texture bytes remain outside source control. Every persisted extent
has full SHA/CRC and every edited old-core word has an exact recorded preimage.
This is a loader ownership contract, not proof of game behavior.
"""
import hashlib, struct, zlib
import music_scatter_contract as old
from resident_loader import need
SCHEMA='new-f-style-scatter-v1'
BASE=0x80260000
MAX_SIZE=0x20000
STATE=(0x80280000,0x80290000)
MUSIC_METADATA_END=0x80250C60
MAX_FILE=0x34000

def checks(b):return dict(sha256=hashlib.sha256(b).hexdigest(),crc32=zlib.crc32(b))
def build(legacy_core,music,extension,core_edits=()):
 need(checks(legacy_core)['sha256']==old.LEGACY_SHA,'authenticated original legacy core')
 core=bytearray(legacy_core);edits=[];seen=set()
 for address,before,after in core_edits:
  off=address-old.BASE
  need(address%4==0 and 0<=off<=old.CORE_SIZE-4 and address not in seen,'unique owned core word')
  need(struct.unpack_from('<I',core,off)[0]==before,'exact core preimage')
  struct.pack_into('<I',core,off,after);seen.add(address);edits.append([address,before,after])
 image=bytes(core)+music+extension;extents=[];offset=0
 for name,dst,b in [('legacy_core',old.BASE,bytes(core)),('music_extension',old.EXT_BASE,music),('f_style_extension',BASE,extension)]:
  extents.append(dict(name=name,file_offset=offset,destination=dst,size=len(b),**checks(b)));offset+=len(b)
 chunks=[]
 for e in extents:
  for local in range(0,e['size'],old.CHUNK_MAX):
   off=e['file_offset']+local;n=min(old.CHUNK_MAX,e['size']-local)
   chunks.append(dict(file_offset=off,destination=e['destination']+local,size=n,crc32=zlib.crc32(image[off:off+n])))
 m=dict(schema=SCHEMA,file_size=len(image),file_sha256=checks(image)['sha256'],file_crc32=zlib.crc32(image),code_extents=extents,chunks=chunks,core_edits=edits,legacy_core_sha256=old.LEGACY_SHA,metadata=[old.METADATA_BASE,MUSIC_METADATA_END],payload=list(old.PAYLOAD),zero_ranges=[list(old.OLD_ZERO),[old.METADATA_BASE,MUSIC_METADATA_END],list(STATE)],no_zero_ranges=[list(old.PAYLOAD)])
 validate(m,image);return m

def validate_geometry(m):
 need(m.get('schema')==SCHEMA,'exact F-style schema');e=m['code_extents']
 need(len(e)==3,'three owned extents')
 for x,name,dst,limit in zip(e,['legacy_core','music_extension','f_style_extension'],[old.BASE,old.EXT_BASE,BASE],[old.CORE_SIZE,old.EXT_MAX,MAX_SIZE]):
  need(x['name']==name and x['destination']==dst and 0<x['size']<=limit and x['size']%2048==0,'extent ownership/bounds')
 need(e[0]['size']==old.CORE_SIZE and m['legacy_core_sha256']==old.LEGACY_SHA,'legacy source identity')
 need(m['metadata']==[old.METADATA_BASE,MUSIC_METADATA_END] and m['payload']==list(old.PAYLOAD),'music ownership unchanged')
 need(m['zero_ranges']==[list(old.OLD_ZERO),m['metadata'],list(STATE)] and m['no_zero_ranges']==[list(old.PAYLOAD)],'exact zero ranges')
 offset=0;chunks=[]
 for x in e:
  need(x['file_offset']==offset,'contiguous file extents');offset+=x['size']
  for local in range(0,x['size'],old.CHUNK_MAX):chunks.append((x['file_offset']+local,x['destination']+local,min(old.CHUNK_MAX,x['size']-local)))
 need(offset==m['file_size']<=MAX_FILE,'bounded file')
 need([(x['file_offset'],x['destination'],x['size'])for x in m['chunks']]==chunks,'exact chunks')
 need(all(type(x['crc32'])is int and 0<=x['crc32']<=0xffffffff for x in e+m['chunks']),'CRC bounds')
 return e

def validate(m,image):
 e=validate_geometry(m);need(type(image)is bytes and len(image)==m['file_size'] and checks(image)==dict(sha256=m['file_sha256'],crc32=m['file_crc32']),'full file identity')
 for x in e:need(checks(image[x['file_offset']:x['file_offset']+x['size']])==dict(sha256=x['sha256'],crc32=x['crc32']),'extent identity')
 for x in m['chunks']:need(zlib.crc32(image[x['file_offset']:x['file_offset']+x['size']])==x['crc32'],'chunk CRC')
 core=bytearray(image[:old.CORE_SIZE]);seen=set()
 for address,before,after in m['core_edits']:
  off=address-old.BASE;need(address%4==0 and 0<=off<=old.CORE_SIZE-4 and address not in seen,'bounded unique old-core patch')
  need(struct.unpack_from('<I',core,off)[0]==after,'patched core word');struct.pack_into('<I',core,off,before);seen.add(address)
 need(checks(core)['sha256']==old.LEGACY_SHA,'all other legacy bytes unchanged')
 return True

def validate_loader(c):
 m=c['scatter_manifest'];e=validate_geometry(m)
 need((c['aux_base'],c['reserved_end'],c['aux_size'],c['aux_sha256'],c['aux_crc'])==(old.BASE,old.BASE+old.CORE_SIZE,m['file_size'],m['file_sha256'],m['file_crc32']),'loader identity')
 need(c['chunks']==[dict(offset=x['file_offset'],destination=x['destination'],size=x['size'],crc=x['crc32'])for x in m['chunks']],'loader chunks')
 need([tuple(x)for x in c['metadata_ranges']]==[(0x80210000,0x80220000)],'legacy metadata')
 need([tuple(x)for x in c['data_ranges']]==[(0x80220000,old.OLD_ZERO[1]),tuple(m['metadata']),STATE,old.PAYLOAD],'explicit mutable ranges')
 need(any(x['destination']<=c['init_entry']<x['destination']+x['size']for x in e),'owned initializer')
 return e
