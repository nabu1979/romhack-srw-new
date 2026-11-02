# SPDX-License-Identifier: MIT
"""Read-only reconstruction of exact adopted v013 target/music profiles.

Requires private original NEW BOOT and authenticated v013 extracted raw media.
Never emits game bytes to version control and never modifies the source.
"""
import hashlib,struct
import new_media as media
import window_frame_target as window
import bgm_target_contract as bgm
import music_media_profile as music
from resident_loader import need,sha,ORIGINAL_SHA
TRACK1_BYTES=276420*2352
TRACK1_SHA='912e434bbef90191ec5e7a8e49bf28cc9b93ad6bb35c7c3378691e1bc1db8825'
EXPECTED={
 'SLPS_005.50':'3b0321679443874dc2a50dd649691afb1fb147ffc89789947cbde8fc49b49e72',
 'NEWCORE.BIN':'dc37a9ffc75381fa0743a2b22abef5de46667e599e7520cb735e56ede45a3491',
 'BGM_SEQ.BIN':'912efb57257aab4485c831d80e7552144af8f75278bd8c5d387aecb9cca4c6a0',
 'BGM_VAB.BIN':'ad64b107cb8086f137a77eb8680cd08eab8c703237062443e592e147f38b62de',
 'BTT/A200_2FF.BIN':'6e161202c683fde83158b251aff3c67348ae2a63ced0dc6c5dcbd25dd7e0597a'}

def inventory(f):
 """Read adopted image; original-only media.inventory deliberately stays strict."""
 p=media.xa.validate_sector(media.sector(f,16),16)
 need(p[:7]==b'\x01CD001\x01' and media.both(p,80)==media.VOLUME,'v013 ISO geometry')
 root=media.record(p[156:156+p[156]]);found={};seen=set()
 def walk(row,prefix):
  key=row['lba'],row['size'];need(key not in seen and len(seen)<32,'directory cycle');seen.add(key)
  for _,r in media.records(media.readfile(f,row)):
   if r['id'] in (b'\0',b'\1'):continue
   name=prefix+r['id'].decode('ascii').removesuffix(';1')
   need(name not in found and r['lba']+(r['size']+2047)//2048<=media.VOLUME,'bounded unique file')
   found[name]=r
   if r['directory']:walk(r,name+'/')
 walk(root,'');need(len(found)==77,'v013 inventory includes wrapper and resident')
 return found

def read_asset(f,row):
 need(0<row['size']<=9*1024*1024,'bounded adopted asset')
 return b''.join(media.xa.validate_sector(media.sector(f,l),l)for l in range(row['lba'],row['lba']+(row['size']+2047)//2048))[:row['size']]

def read(original_boot,v013_raw):
 need(sha(original_boot)==ORIGINAL_SHA,'exact original NEW BOOT')
 with media.regular(v013_raw)as f:
  stable=media.fingerprint(f);h=hashlib.sha256();remaining=TRACK1_BYTES
  while remaining:
   b=f.read(min(remaining,1<<20));need(bool(b),'complete v013 track1');remaining-=len(b);h.update(b)
  need(h.hexdigest()==TRACK1_SHA,'exact accepted v013 data track')
  entries=inventory(f);blobs={name:read_asset(f,entries[name])for name in EXPECTED}
  need(media.fingerprint(f)==stable,'stable v013 input')
 for name,data in blobs.items():need(sha(data)==EXPECTED[name],'exact v013 '+name)
 target=blobs['SLPS_005.50'];base=bytearray(target);struct.pack_into('<4H',base,window.OFFSET,*window.OLD)
 mem=bytearray(original_boot);mem[0x22f0]=8;patches=[]
 for address in bgm.TABLES:
  off=address-0x80030000+2048
  patches.append(dict(address=address,old_hex=bytes(mem[off:off+bgm.SIZE]).hex(),new_hex=bytes(base[off:off+bgm.SIZE]).hex()))
 bp=bgm.build(bytes(mem),bytes(base),patches);rebuilt,wp=window.build(bytes(base),bp)
 need(rebuilt==target,'exact adopted target reconstruction')
 mp=music.build(target,blobs['BGM_SEQ.BIN'],blobs['BGM_VAB.BIN'],{name:(entries[name]['lba'],entries[name]['size'])for name in ('BGM_SEQ.BIN','BGM_VAB.BIN')})
 import early_input_extension
 old,_=early_input_extension.generate(mp['catalog'],mp['directory_words'],mp['revision'])
 need(old==blobs['NEWCORE.BIN'],'v013 exact source regeneration before upgrade')
 return blobs,wp,mp
