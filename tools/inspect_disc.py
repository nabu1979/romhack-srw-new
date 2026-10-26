#!/usr/bin/env python3
"""Read-only Mode2/Form1 ISO inventory and BOOT identity; private outputs only.

ISO sector parsing adapted from the prior EX inspector. Game offsets/formats are
not assumed: each disc must pass sector/PVD/directory/BOOT format checks.
"""
import argparse,hashlib,json,re,struct
from pathlib import Path

def need(v,m):
 if not v:raise ValueError(m)
def both(d,o,w=4):
 a=int.from_bytes(d[o:o+w],'little');b=int.from_bytes(d[o+w:o+2*w],'big');need(a==b,'dual endian mismatch');return a
def inspect(path,out):
 out=out.resolve()
 need(not out.exists() and 'private' in out.parts,'fresh private output required')
 with path.open('rb') as f:
  size=path.stat().st_size;need(size%2352==0,'raw sectors')
  def sector(lba):
   need(0<=lba<size//2352,'sector bounds');f.seek(lba*2352);d=f.read(2352)
   need(d[:12]==b'\0'+b'\xff'*10+b'\0' and d[15]==2,'Mode2 sector')
   need(d[16:20]==d[20:24] and not d[18]&32,'Form1 subheader');return d[24:2072]
  p=sector(16);need(p[:7]==b'\x01CD001\x01','ISO primary descriptor');vol=both(p,80);need(both(p,128,2)==2048,'2048 blocks')
  def rec(d):
   need(len(d)>=34,'record size');return {'lba':both(d,2),'size':both(d,10),'directory':bool(d[25]&2),'name':d[33:33+d[32]].decode('ascii')}
  def read(r):
   need(r['size']<4*1024*1024,'small file bound');return b''.join(sector(i) for i in range(r['lba'],r['lba']+(r['size']+2047)//2048))[:r['size']]
  root=rec(p[156:156+p[156]]);entries={};seen=set()
  def walk(r,prefix):
   need((r['lba'],r['size']) not in seen and len(seen)<100,'directory cycle');seen.add((r['lba'],r['size']));d=read(r);o=0
   while o<len(d):
    n=d[o]
    if not n:o=(o//2048+1)*2048;continue
    need(o+n<=len(d),'record bound');x=rec(d[o:o+n]);o+=n
    if x['name'] in ('\0','\1'):continue
    name=prefix+x.pop('name').removesuffix(';1');need(name not in entries,'duplicate name')
    entries[name]=x
    if x['directory']:walk(x,name+'/')
  walk(root,'');need('SYSTEM.CNF' in entries,'system configuration')
  cnf=read(entries['SYSTEM.CNF']);m=re.search(rb'BOOT\s*=\s*cdrom:\\([^;\r\n]+)',cnf,re.I);need(m,'BOOT declared')
  name=m[1].decode('ascii');need(name in entries,'BOOT entry');boot=read(entries[name]);need(boot[:8]==b'PS-X EXE','PSX executable')
  fields=dict(zip(('pc','gp','load','load_size'),struct.unpack_from('<IIII',boot,0x10)))
  need(fields['load_size']+2048<=len(boot),'BOOT payload')
  report={'schema':'srw-new-original-identity-v1','raw_sector_count':size//2352,'iso_volume_sectors':vol,'volume_id':p[40:72].decode('ascii').strip(),'entries':entries,'boot':{'name':name,'sha256':hashlib.sha256(boot).hexdigest(),'size':len(boot),**fields},'runtime_verified':False}
  out.mkdir();(out/'BOOT.bin').write_bytes(boot);(out/'IDENTITY.json').write_text(json.dumps(report,indent=2));return report
if __name__=='__main__':
 a=argparse.ArgumentParser();a.add_argument('image',type=Path);a.add_argument('private_output',type=Path);x=a.parse_args();print(json.dumps(inspect(x.image,x.private_output),indent=2))
