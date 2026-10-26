# SPDX-License-Identifier: MIT
"""Stream one stored ZIP directly into four private transport parts.

No combined ZIP is written. Output matches the existing srw-zip-parts-v1 Colab
helper. ZIP CRC, CHD transport hashes, archive and each part are read back.
This validates transport, not CHD internals or gameplay. Never deletes outputs.
"""
import argparse
import bisect
import hashlib
import io
import json
import math
import os
from pathlib import Path
import shutil
import stat
import zipfile
from build_mem8_diagnostic import destination

CHUNK=1024*1024
PART_LIMIT=100_000_000  # every part strictly below 100 decimal MB
FORMAT='srw-zip-parts-v1'


def need(ok,message):
    if not ok:raise ValueError(message)


def digest_stream(stream):
    sha,md5,count=hashlib.sha256(),hashlib.md5(),0
    while data:=stream.read(CHUNK):
        sha.update(data);md5.update(data);count+=len(data)
    return {'bytes':count,'sha256':sha.hexdigest(),'md5':md5.hexdigest()}


def digest(path):
    with Path(path).open('rb') as f:return digest_stream(f)


def identity(s):
    return s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns


class PartWriter(io.RawIOBase):
    """Nonseekable ZIP destination with a known bounded total size."""
    def __init__(self,out,name,total):
        super().__init__();self.out=Path(out);self.name=name;self.total=total
        self.part_size=math.ceil(total/4);self.position=0;self.file=None;self.number=0
        self.sha=hashlib.sha256();self.md5=hashlib.md5();self.parts=[];self.records=[]
        self.part_sha=None;self.part_count=0
    def writable(self):return True
    def seekable(self):return False
    def tell(self):return self.position
    def write(self,data):
        if self.closed:raise ValueError('closed writer')
        need(self.position+len(data)<=self.total,'ZIP exceeds predicted size')
        count=len(data);view=memoryview(data)
        while view:
            if self.file is None:
                self.number+=1;need(self.number<=4,'More than four parts')
                p=self.out/f'{self.name}.{self.number:03d}'
                self.file=p.open('xb');self.parts.append(p)
                self.part_sha=hashlib.sha256();self.part_count=0
            remain=self.part_size-(self.position%self.part_size)
            chunk=view[:remain];written=self.file.write(chunk)
            need(written==len(chunk),'Short part write')
            self.sha.update(chunk);self.md5.update(chunk);self.position+=written
            self.part_sha.update(chunk);self.part_count+=written
            view=view[written:]
            if self.position%self.part_size==0:self.finish_part()
        return count
    def finish_part(self):
        self.file.close();self.file=None
        self.records.append({'name':self.parts[-1].name,'bytes':self.part_count,'sha256':self.part_sha.hexdigest()})
    def finish(self):
        if self.file is not None:self.finish_part()
        need(self.position==self.total and len(self.parts)==4,'Incomplete four-part ZIP')
        return {'bytes':self.position,'sha256':self.sha.hexdigest(),'md5':self.md5.hexdigest()}
    def close(self):
        if self.file is not None:self.file.close();self.file=None
        super().close()


class JoinedParts(io.RawIOBase):
    """Seekable read-only view; never creates a joined ZIP on disk."""
    def __init__(self,paths):
        super().__init__();self.files=[];self.starts=[0];self.position=0
        try:
            for path in paths:
                path=Path(path);need(not path.is_symlink(),'Symlink part')
                f=path.open('rb');self.files.append(f)
                self.starts.append(self.starts[-1]+os.fstat(f.fileno()).st_size)
        except BaseException:
            self.close();raise
    def readable(self):return True
    def seekable(self):return True
    def tell(self):return self.position
    def seek(self,offset,whence=io.SEEK_SET):
        if whence==io.SEEK_SET:position=offset
        elif whence==io.SEEK_CUR:position=self.position+offset
        elif whence==io.SEEK_END:position=self.starts[-1]+offset
        else:raise ValueError('Invalid whence')
        if position<0:raise ValueError('Negative seek')
        self.position=position;return position
    def read(self,size=-1):
        if self.closed:raise ValueError('closed reader')
        size=self.starts[-1]-self.position if size is None or size<0 else min(size,max(0,self.starts[-1]-self.position))
        chunks=[]
        while size>0:
            index=bisect.bisect_right(self.starts,self.position)-1
            relative=self.position-self.starts[index]
            self.files[index].seek(relative)
            data=self.files[index].read(min(size,self.starts[index+1]-self.position))
            need(bool(data),'Truncated part during virtual read')
            chunks.append(data);self.position+=len(data);size-=len(data)
        return b''.join(chunks)
    def close(self):
        for f in self.files:f.close()
        super().close()


def split(source,output,*,expected_size,expected_sha256=None,expected_md5=None):
    source=Path(source)
    need(source.is_file() and not source.is_symlink() and source.suffix.lower()=='.chd','Source must be regular CHD')
    name=source.name
    need('/'not in name and '\\'not in name and '\0'not in name,'Plain CHD filename required')
    before=source.stat();need(stat.S_ISREG(before.st_mode),'Regular file required')
    need(before.st_size==expected_size and expected_size>=8,'Source size mismatch')
    with source.open('rb')as f:need(f.read(8)==b'MComprHD','CHD signature mismatch')
    source_hash=digest(source)
    for key,expected in [('sha256',expected_sha256),('md5',expected_md5)]:
        if expected is not None:need(source_hash[key]==expected.lower(),'Source '+key+' mismatch')
    need(identity(source.stat())==identity(before),'Source stat changed during verification')
    try:encoded=name.encode('ascii')
    except UnicodeEncodeError:encoded=name.encode('utf-8')
    # Stored member, nonseekable output: local30 + descriptor16 + central46 +
    # EOCD22 + filename twice. ZIP64 is intentionally excluded by size bound.
    total=expected_size+114+2*len(encoded)
    need(math.ceil(total/4)<PART_LIMIT,'Four parts would reach 100 MB limit')
    out=destination(output)
    parent=out.parent
    while not parent.exists():parent=parent.parent
    need(shutil.disk_usage(parent).free>=total+16*1024*1024,'Insufficient free space; no files deleted')
    out.mkdir(parents=True,mode=0o700)
    archive_name=source.stem+'.zip'
    writer=PartWriter(out,archive_name,total)
    try:
        info=zipfile.ZipInfo(name,date_time=(1980,1,1,0,0,0))
        info.compress_type=zipfile.ZIP_STORED;info.file_size=expected_size
        info.external_attr=(stat.S_IFREG|0o600)<<16
        copied_sha,copied_md5,copied_count=hashlib.sha256(),hashlib.md5(),0
        with zipfile.ZipFile(writer,'w',compression=zipfile.ZIP_STORED,allowZip64=False)as zf:
            with source.open('rb')as src,zf.open(info,'w',force_zip64=False)as member:
                need(identity(os.fstat(src.fileno()))==identity(before),'Source replaced before read')
                while data:=src.read(CHUNK):
                    member.write(data);copied_sha.update(data);copied_md5.update(data);copied_count+=len(data)
                need(identity(os.fstat(src.fileno()))==identity(before),'Source changed while archiving')
        archive_hash=writer.finish()
    finally:writer.close()
    need(identity(source.stat())==identity(before),'Source stat changed after archiving')
    need({'bytes':copied_count,'sha256':copied_sha.hexdigest(),'md5':copied_md5.hexdigest()}==source_hash,'Source content changed')
    parts=[]
    for path,written_record in zip(writer.parts,writer.records):
        h=digest(path);need(0<h['bytes']<PART_LIMIT,'Part size bound')
        record={'name':path.name,'bytes':h['bytes'],'sha256':h['sha256']}
        need(record==written_record,'Part readback mismatch');parts.append(record)
    with JoinedParts(writer.parts)as joined:
        need(digest_stream(joined)==archive_hash,'Archive concatenated readback mismatch')
        joined.seek(0)
        with zipfile.ZipFile(joined,'r')as zf:
            infos=zf.infolist()
            need(len(infos)==1 and infos[0].filename==name and infos[0].file_size==expected_size,'ZIP member mismatch')
            need(infos[0].compress_type==zipfile.ZIP_STORED,'ZIP must be stored')
            with zf.open(name)as member:need(digest_stream(member)==source_hash,'ZIP member CRC/hash readback mismatch')
    need(identity(source.stat())==identity(before),'Source stat changed after readback')
    manifest={'format':FORMAT,'source':{'name':name,**source_hash},
              'archive':{'name':archive_name,**archive_hash},'parts':parts,
              'source_checksum_basis':'source bytes stat-stable before/after stream; optional expected checksum compared when supplied',
              'verification':'all part bytes re-read; virtual ZIP CRC and source hash checked; not gameplay'}
    manifest_path=out/'manifest.json'
    with manifest_path.open('x',encoding='utf-8')as f:json.dump(manifest,f,ensure_ascii=False,indent=2);f.write('\n')
    need(json.loads(manifest_path.read_text())==manifest,'Manifest readback mismatch')
    return manifest_path


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source',required=True);p.add_argument('--output',required=True)
    p.add_argument('--expected-size',type=int,required=True);p.add_argument('--expected-sha256')
    a=p.parse_args();print(split(a.source,a.output,expected_size=a.expected_size,expected_sha256=a.expected_sha256))
