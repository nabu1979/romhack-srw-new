# SPDX-License-Identifier: MIT
"""Exact SRW-new named-wrapper media plan and exclusive streaming writer.

No gameplay claim. Binaries stay private. Caller must supply reviewed artifact
hashes and, for writing, the hash of the complete reviewed plan. Original inputs
are opened read-only; all old ISO owners, audio and final parity exception stay.
"""
import hashlib
import json
import os
import stat
import struct
from pathlib import Path
import xa_sector as xa

RAW, DATA = 2352, 2048
SECTORS, AUDIO_SECTORS, VOLUME = 276420, 13650, 290070
FREE_BEGIN, FREE_END = 276270, 276419  # End exclusive; last sector never touched.
TRACK1_SHA = 'efc65e158032775b711293030f3ac2cd3b48d0c09704accd2dfe25c68b1d909b'
TRACK2_SHA = '2fbf5a94ffc8b475741529c4a95d580c937ca37db31db227e0d6c7a917a1e95f'
BOOT_SHA = '72062905696ec39575ed3593f3d3a93f6fc330263d7f1328afb76e737ac05a50'
TARGET_SHA = '8dc72f4cc556c91dac7cd249def738f3f57334bb2e5bcf4bc22a65ba47ac5476'
LAST_SHA = '92400596a8f8635685f6fba99283fa951a651b371e7a35480d33b4f770ef10ab'
NAMES = ('NEWBOOT.EXE', 'NEWCORE.BIN', 'SLPS_005.50')
BOOT_FILENAMES = ('NEWBOOT.EXE', 'SRWNEW.EXE')

def validate_boot_filename(name):
    need(name in BOOT_FILENAMES, 'reviewed 8.3 boot identity only')
    base, extension = name.split('.')
    need(1 <= len(base) <= 8 and extension == 'EXE', 'boot ISO 8.3 format')
    return name
need = xa.need

def sha(b): return hashlib.sha256(b).hexdigest()
def encoded(value): return json.dumps(value, sort_keys=True, separators=(',', ':')).encode()
def plan_hash(report): return sha(encoded(report))
def both(b, o, width=4):
    a, c = int.from_bytes(b[o:o+width], 'little'), int.from_bytes(b[o+width:o+2*width], 'big')
    need(a == c, 'ISO dual-endian mismatch')
    return a

def bi(v): return v.to_bytes(4, 'little') + v.to_bytes(4, 'big')
def regular(path):
    p = Path(os.path.abspath(path))
    need(p.resolve() == p, 'unaliased regular input required')
    fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    if not stat.S_ISREG(os.fstat(fd).st_mode):
        os.close(fd)
        raise ValueError('regular input required')
    return os.fdopen(fd, 'rb')

def fingerprint(f):
    s = os.fstat(f.fileno())
    return s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns

def hashfile(f):
    f.seek(0); h = hashlib.sha256()
    for b in iter(lambda: f.read(1048576), b''): h.update(b)
    return h.hexdigest()

def sector(f, lba):
    need(0 <= lba < SECTORS, 'data-track sector bound')
    f.seek(lba * RAW); b = f.read(RAW)
    need(len(b) == RAW, 'short sector')
    return b

def record(b):
    need(len(b) >= 34 and b[0] == len(b) and 33+b[32] <= len(b), 'directory record')
    need(b[26:28] == b'\0\0' and both(b, 28, 2) == 1, 'single-volume contiguous record')
    return dict(lba=both(b, 2), size=both(b, 10), directory=bool(b[25] & 2), id=b[33:33+b[32]])

def records(data):
    rows=[]; p=0
    while p < len(data):
        n=data[p]
        if not n:
            end=min(len(data), (p//DATA+1)*DATA)
            need(not any(data[p:end]), 'nonzero directory padding'); p=end; continue
        need(p+n<=len(data) and p//DATA==(p+n-1)//DATA, 'directory record bounds')
        b=data[p:p+n]; rows.append((b,record(b))); p+=n
    return rows

def readfile(f, row):
    need(0 <= row['size'] <= 4*1024*1024, 'small metadata/input bound')
    return b''.join(xa.validate_sector(sector(f,l),l) for l in range(row['lba'],row['lba']+(row['size']+DATA-1)//DATA))[:row['size']]

def inventory(f):
    p=xa.validate_sector(sector(f,16),16)
    need(p[:7]==b'\x01CD001\x01' and p[40:72].rstrip()==b'SLPS_00550', 'exact main PVD')
    need(both(p,80)==VOLUME and both(p,128,2)==DATA, 'exact volume geometry')
    root=record(p[156:156+p[156]])
    need((root['lba'],root['size'])==(22,2048), 'exact root geometry')
    need(xa.validate_sector(sector(f,17),17)[:7]==b'\xffCD001\x01', 'volume terminator')
    found={}; seen=set()
    def walk(row,prefix):
        key=row['lba'],row['size']; need(key not in seen and len(seen)<32, 'directory cycle')
        seen.add(key)
        for raw,r in records(readfile(f,row)):
            if r['id'] in (b'\0',b'\1'): continue
            name=prefix+r['id'].decode('ascii').removesuffix(';1')
            need(name not in found and r['lba']+(r['size']+DATA-1)//DATA<=VOLUME, 'unique bounded owner')
            found[name]=r
            if r['directory']: walk(r,name+'/')
    walk(root,'')
    need(len(found)==75 and sha(readfile(f,found['SLPS_005.50']))==BOOT_SHA, 'exact original inventory/BOOT')
    return found

def root_edit(data, extents, system_size):
    need(len(set(extents).intersection(BOOT_FILENAMES)) <= 1, 'single wrapper owner')
    rows=records(data); need(rows[0][1]['id']==b'\0' and rows[1][1]['id']==b'\1','root dot entries')
    old={r['id']:b for b,r in rows[2:]}
    need(len(old)==len(rows)-2 and list(old)==sorted(old),'sorted unique root')
    template=old[b'SYSTEM.CNF;1']; new=dict(old)
    new[b'SYSTEM.CNF;1']=template[:10]+bi(system_size)+template[18:]
    ext_at=33+template[32]+(template[32]%2==0)
    suffix=template[ext_at:]  # Preserve original XA system-use attributes.
    for name,(lba,size) in extents.items():
        need(name in BOOT_FILENAMES + ('NEWCORE.BIN',), 'only new wrapper/core owner')
        ident=(name+';1').encode(); need(ident not in old,'no existing owner replacement')
        n=33+len(ident)+(len(ident)%2==0)+len(suffix)
        r=bytearray(n);r[0]=n;r[2:10]=bi(lba);r[10:18]=bi(size);r[18:25]=template[18:25]
        r[28:32]=b'\1\0\0\1';r[32]=len(ident);r[33:33+len(ident)]=ident
        r[33+len(ident)+(len(ident)%2==0):]=suffix;new[ident]=bytes(r)
    out=b''.join([rows[0][0],rows[1][0]]+[new[k] for k in sorted(new)])
    need(len(out)<=DATA, 'root capacity')
    need(all(new[k]==(v[:10]+bi(system_size)+v[18:] if k==b'SYSTEM.CNF;1' else v) for k,v in old.items()),'old root owners preserved')
    return out.ljust(DATA,b'\0'),len(out)

def free_sector(b,lba):
    need(b[:12]==xa.SYNC and b[12:15]==xa.address(lba) and b[15]==2,'free sector address')
    need(not any(b[16:2072]) and xa.regenerated(b)==b,'free zero/parity preimage')

def new_extent_layout(core, wrapper_size=38912, scatter_manifest=None, boot_filename="NEWBOOT.EXE"):
    """Pure named-artifact geometry; no disc I/O or write authorization."""
    validate_boot_filename(boot_filename)
    need(wrapper_size==38912,'wrapper bounded geometry')
    if scatter_manifest is None:
        need(len(core)==65536,'legacy core size')
    else:
        if scatter_manifest.get('schema')=='new-f-style-scatter-v1':
            from f_style_scatter import validate
        elif scatter_manifest.get('schema')=='new-music-scatter-proposal-v1':
            from music_scatter_contract import validate
        else:
            from resident_scatter_contract import validate
        validate(scatter_manifest,core)
        need(65536<len(core)<=(0x34000 if scatter_manifest.get('schema')=='new-f-style-scatter-v1' else 81920),'bounded scatter core size')
    extents={boot_filename:(FREE_BEGIN,wrapper_size),'NEWCORE.BIN':(FREE_BEGIN+19,len(core))}
    end=FREE_BEGIN+19+(len(core)+DATA-1)//DATA
    need(end<=FREE_END,'new extents fit reviewed free region')
    return extents,end


def new_extent_submode(lba,end):
    need(FREE_BEGIN<=lba<end<=FREE_END,'new sector geometry')
    return 0x89 if lba in (FREE_BEGIN+18,end-1) else 8


def prepare(track1, track2, wrapper, core, target, expected_artifact_hashes, scatter_manifest=None, target_profile=None, boot_filename="NEWBOOT.EXE"):
    validate_boot_filename(boot_filename)
    blobs={}
    for name,path in zip(NAMES,(wrapper,core,target)):
        with regular(path) as f:
            fp=fingerprint(f);blobs[name]=f.read();need(fp==fingerprint(f),'artifact changed')
        need(name in expected_artifact_hashes and sha(blobs[name])==expected_artifact_hashes[name], 'reviewed artifact SHA')
    w,c,t=(blobs[n] for n in NAMES)
    need(len(w)==38912 and w[:8]==b'PS-X EXE' and struct.unpack_from('<IIII',w,0x10)==(0x801e8000,0,0x801e0000,36864),'wrapper bounded geometry')
    need(struct.unpack_from('<I',w,0x30)[0]==0x801ffff0,'original stack geometry')
    need(b'cdrom:\\SLPS_005.50;1\0' in w and b'cdrom:\\NEWCORE.BIN;1\0' in w,'new wrapper names')
    if target_profile is None:
        need(sha(t)==TARGET_SHA,'reviewed MEM8 target only')
    else:
        from bgm_target_contract import SCHEMA as MUSIC_TARGET_SCHEMA
        if target_profile.get('schema')==MUSIC_TARGET_SCHEMA:
            from bgm_target_contract import validate as validate_target
        else:
            from window_frame_target import validate as validate_target
        validate_target(t,target_profile)
    extents,end=new_extent_layout(c,len(w),scatter_manifest,boot_filename)
    with regular(track1) as f,regular(track2) as audio:
        fps=[fingerprint(x) for x in (f,audio)]
        need(fps[0][2]==SECTORS*RAW and hashfile(f)==TRACK1_SHA,'original Track1 SHA/size')
        need(fps[1][2]==AUDIO_SECTORS*RAW and hashfile(audio)==TRACK2_SHA,'original audio SHA/size')
        entries=inventory(f); owners=[(0,23)]+[(r['lba'],r['lba']+(r['size']+DATA-1)//DATA) for r in entries.values()]
        need(end<=FREE_END and all(end<=lo or hi<=FREE_BEGIN for lo,hi in owners),'new extents unowned')
        sys=readfile(f,entries['SYSTEM.CNF'])
        need(sys.count(b'SLPS_005.50')==1 and sys.count(b'BOOT')==1,'single original BOOT declaration')
        newsys=sys.replace(b'SLPS_005.50',boot_filename.encode('ascii'));need(len(newsys)<DATA,'bounded SYSTEM.CNF')
        root,used=root_edit(xa.validate_sector(sector(f,22),22),extents,len(newsys))
        payloads={22:root,entries['SYSTEM.CNF']['lba']:newsys.ljust(DATA,b'\0')}
        oldboot=readfile(f,entries['SLPS_005.50'])
        need(len(oldboot)==len(t) and oldboot[:2048]==t[:2048],'target header/extent preserved')
        need(sha(oldboot)==BOOT_SHA,'exact original BOOT')
        if target_profile is None:
            need([i for i,(a,b) in enumerate(zip(oldboot,t)) if a!=b]==[0x22f0] and (oldboot[0x22f0],t[0x22f0])==(2,8),'only reviewed MEM8 byte')
        else:
            validate_target(t,target_profile) # reverse exact two tables must reconstruct MEM8
        for i in range((len(t)+DATA-1)//DATA):
            old,new=oldboot[i*DATA:(i+1)*DATA],t[i*DATA:(i+1)*DATA]
            if old!=new:
                l=entries['SLPS_005.50']['lba']+i;payload=xa.validate_sector(sector(f,l),l)
                need(payload[:len(old)]==old,'BOOT sector preimage');payloads[l]=new+payload[len(new):]
        for name in NAMES[:2]:
            media_name=boot_filename if name==NAMES[0] else name
            start,_=extents[media_name];blob=blobs[name]
            for i in range((len(blob)+DATA-1)//DATA):payloads[start+i]=blob[i*DATA:(i+1)*DATA].ljust(DATA,b'\0')
        pairs={}; changes=[]
        for l,payload in sorted(payloads.items()):
            old=sector(f,l);new=bytearray(old)
            if FREE_BEGIN<=l<end:
                free_sector(old,l);mode=new_extent_submode(l,end)
                new[16:24]=bytes((0,0,mode,0))*2
            else:xa.validate_sector(old,l)
            new[24:2072]=payload;new=xa.regenerated(new)
            need(xa.validate_sector(new,l)==payload and new!=old,'valid changed sector')
            pairs[l]=(old,new);changes.append(dict(lba=l,before_sha256=sha(old),after_sha256=sha(new)))
        need(sha(sector(f,SECTORS-1))==LAST_SHA,'last original sector preserved')
        need([fingerprint(x) for x in (f,audio)]==fps,'original stability')
    report=dict(schema='srw-new-named-wrapper-media-v1',artifacts={n:dict(bytes=len(b),sha256=sha(b)) for n,b in blobs.items()},new_extents=extents,root_bytes_used=used,root_bytes_spare=DATA-used,track1_sha256=TRACK1_SHA,track2_sha256=TRACK2_SHA,last_sector_sha256=LAST_SHA,changed_sectors=changes,runtime_verified=False)
    if boot_filename!=NAMES[0]:
        report["boot_identity"]={"ISO_filename":boot_filename,"SYSTEM_CNF_boot": "cdrom:\\"+boot_filename+";1","derived_DuckStation_ID":boot_filename.replace(".",""),"local_wrapper_artifact":NAMES[0]}
    return report,pairs

def write_track(source,dest,pairs,sectors,expected_sha):
    """Streaming whitelist writer; inverse hash proves all other sectors intact."""
    initial=fingerprint(source)
    source.seek(0); before=hashlib.sha256(); after=hashlib.sha256(); inverse=hashlib.sha256();seen=set()
    with dest.open('xb') as out:
        for l in range(sectors):
            old=source.read(RAW);need(len(old)==RAW,'short source')
            before.update(old);new=old
            if l in pairs:
                pre,new=pairs[l];need(pre==old and len(new)==RAW,'sector preimage');seen.add(l)
            out.write(new);after.update(new);inverse.update(pairs[l][0] if l in pairs else new)
        need(not source.read(1) and seen==set(pairs),'full source/change coverage')
        out.flush();os.fsync(out.fileno())
    need(before.hexdigest()==inverse.hexdigest()==expected_sha,'source/inverse full SHA')
    source.seek(0);checked=hashlib.sha256()
    with regular(dest) as output:
        for l in range(sectors):
            old,new=source.read(RAW),output.read(RAW)
            need(new==(pairs[l][1] if l in pairs else old),'full output reread whitelist')
            checked.update(new)
        need(not output.read(1) and checked.hexdigest()==after.hexdigest(),'full output reread SHA')
    need(initial==fingerprint(source),'source changed during write/readback')
    return after.hexdigest()

def write(track1,track2,wrapper,core,target,expected_artifact_hashes,expected_plan_hash,private_output,scatter_manifest=None,boot_filename="NEWBOOT.EXE"):
    if scatter_manifest is None:
        report,pairs=prepare(track1,track2,wrapper,core,target,expected_artifact_hashes,boot_filename=boot_filename)
    else:
        report,pairs=prepare(track1,track2,wrapper,core,target,expected_artifact_hashes,scatter_manifest=scatter_manifest,boot_filename=boot_filename)
    need(plan_hash(report)==expected_plan_hash,'reviewed complete plan SHA')
    out=Path(private_output).absolute()
    need(out.resolve()==out and 'private' in out.parts and not os.path.lexists(out),'fresh private output')
    out.mkdir(parents=True,mode=0o700)
    with regular(track1) as f:
        report['output_track1_sha256']=write_track(f,out/'track1.bin',pairs,SECTORS,TRACK1_SHA)
    with regular(track2) as f:
        report['output_track2_sha256']=write_track(f,out/'track2.bin',{},AUDIO_SECTORS,TRACK2_SHA)
    (out/'candidate.cue').write_text('FILE "track1.bin" BINARY\n  TRACK 01 MODE2/2352\n    INDEX 01 00:00:00\nFILE "track2.bin" BINARY\n  TRACK 02 AUDIO\n    INDEX 00 00:00:00\n    INDEX 01 00:02:00\n')
    report['whole_output_reread']=True;report['reviewed_plan_sha256']=expected_plan_hash
    (out/'MEDIA.json').write_text(json.dumps(report,indent=2)+'\n')
    return report
