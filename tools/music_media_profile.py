# SPDX-License-Identifier: MIT
"""Metadata-only cache profile for exact rebuilt native music archives.
CdlFILE location/size/names are verified separately against rebuilt ISO records.
Cold init discards all old publications; media epoch isolates disc changes.
"""
import hashlib,json,struct
from resident_loader import need
from bgm_replacement import table,TABLES
NAMES={12:b'BGM_SEQ.BIN;1',13:b'BGM_VAB.BIN;1'}

def location(lba):
 need(type(lba)is int and 0<=lba<276420,'data track LBA')
 frame=lba+150;m,rem=divmod(frame,4500);s,f=divmod(rem,75)
 def bcd(v):need(0<=v<=99,'BCD range');return (v//10)*16+v%10
 return bytes((bcd(m),bcd(s),bcd(f),0))

def build(boot,seq,bank,extents):
 catalog=[];dirs={};files={}
 for file,kind,data in ((12,'seq',seq),(13,'bank',bank)):
  name=NAMES[file].decode().split(';')[0];lba,size=extents[name]
  need(size==len(data) and size>0,'exact archive extent size')
  need(lba+(size+2047)//2048<=276420,'extent in data track')
  record=location(lba)+struct.pack('<I',size)+NAMES[file].ljust(16,b'\0')
  dirs[file]=struct.unpack('<6I',record)
  rows=table(boot,TABLES[kind])
  for off,n in rows:need(n>0 and off+n<=size,'logical music record inside archive');catalog.append((file,off,n))
  files[name]=dict(lba=lba,bytes=size,sha256=hashlib.sha256(data).hexdigest())
 # Exact duplicates share a source tuple; request validator recognizes the same
 # immutable bytes, not a guessed track index. Keep all47 rows in identity.
 basis=dict(files=files,catalog=catalog,directory_words=dirs)
 encoded=json.dumps(basis,sort_keys=True,separators=(',',':')).encode();identity=hashlib.sha256(encoded).hexdigest()
 revision=int(identity[:8],16)or 1
 return dict(schema='new-music-exact-media-profile-v1',**basis,identity_sha256=identity,revision=revision)
