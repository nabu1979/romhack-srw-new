# SPDX-License-Identifier: MIT
"""Build a private, UNDELIVERED single-press + MAP decode-cache bundle.

Keeps native CD reads. This is not a media builder or a live speedup claim.
Existing delivered single-press files are never overwritten.
"""
import argparse
import json
from pathlib import Path
from build_mem8_diagnostic import destination
from build_single_press_trial import MAP_SHA
from resident_loader import Asm, ORIGINAL_SHA, MEM8_SHA, sha, need, make_contract, generate as loader
import skip_single_press as skip
import map_decode_cache as cache

PACKED_SHA='775c29bd79817f4d45f0c486cf9deef0d85be43463272bfb3fb7467c6f0b3545'
SHIM=0x8020F000


def compose(original, packed, decoded):
    need(sha(original)==ORIGINAL_SHA,'Exact original BOOT')
    need(sha(packed)==PACKED_SHA and sha(decoded)==MAP_SHA,'Exact original MAP input/output')
    target=bytearray(original);need(target[0x22f0]==2,'SetMem preimage');target[0x22f0]=8;target=bytes(target)
    need(sha(target)==MEM8_SHA,'Exact MEM8 target')
    original_core, old=skip.contract(original,target)
    skip_raw, skip_asm=skip.generate(); raw, asm=cache.generate()
    need(skip.ENTRY+len(skip_raw)<=asm.base and asm.base+len(raw)<=SHIM,'Resident code ownership overlap')
    a=Asm(SHIM);a.label('init');a.add('sp','sp',-8);a.sw('ra',4,'sp')
    a.call(skip_asm.labels['init']);a.add('v0','v0',-1);a.b(5,'v0','zero','failed')
    a.call(asm.labels['init']);a.jump('done');a.label('failed');a.li('v0',0)
    a.label('done');a.load('ra',4,'sp');a.add('sp','sp',8);a.jr('ra');shim=a.finish()
    need(SHIM+len(shim)<=skip.ENTRY+65536,'Init shim ownership')
    core=bytearray(original_core)
    for address,data in [(asm.base,raw),(SHIM,shim)]:
        offset=address-skip.ENTRY;need(not any(core[offset:offset+len(data)]),'Only unused core bytes may be extended')
        core[offset:offset+len(data)]=data
    need(int.from_bytes(target[2048+cache.CALLSITE+4-0x80030000:2048+cache.CALLSITE+8-0x80030000],'little')==cache.DELAY,'Original call delay slot')
    patches=list(old['patches'])+[(cache.CALLSITE,cache.PREIMAGE,(3<<26)|((asm.labels['entry']>>2)&0x3ffffff))]
    c=make_contract(target,MEM8_SHA,bytes(core),patches,skip.ENTRY,skip.ENTRY+65536,init_entry=SHIM,
                    metadata_ranges=[(skip.STATE,skip.STATE_END),(cache.STATE,cache.STATE_END)],
                    data_ranges=[(cache.DECODED,cache.PAYLOAD_END)])
    wrapper=loader(c)
    blobs={'NEWBOOT.EXE':wrapper['exe'],'NEWCORE.BIN':bytes(core),'SLPS_005.50':target}
    report=dict(schema='srw-new-map-decode-cache-bundle-v1',mode='single_press_plus_map_decode_cache',
        delivered=False,media_generated=False,gameplay_verified=False,native_cd_reads_preserved=True,
        artifacts={n:dict(bytes=len(b),sha256=sha(b))for n,b in blobs.items()},loader_contract=c,
        core_segments=dict(skip=[skip.ENTRY,skip.ENTRY+len(skip_raw)],cache=[asm.base,asm.base+len(raw)],init=[SHIM,SHIM+len(shim)]),
        packed_sha256=PACKED_SHA,decoded_sha256=MAP_SHA,
        limits=['CRC32 detects ordinary corruption; it is not cryptographic authentication.',
                'Model instruction counts are not wall time, CD waits, audio or gameplay validation.',
                'Existing delivered single-press CHD remains unchanged.'])
    return blobs,report


def build(original,packed,decoded,output):
    blobs,report=compose(Path(original).read_bytes(),Path(packed).read_bytes(),Path(decoded).read_bytes())
    out=destination(output);out.mkdir(parents=True,mode=0o700)
    for name,data in blobs.items():(out/name).write_bytes(data)
    (out/'BUILD.json').write_text(json.dumps(report,indent=2)+'\n')
    for name,data in blobs.items():need((out/name).read_bytes()==data,'Artifact readback')
    return report


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('original','packed','decoded','output'):p.add_argument('--'+name,required=True)
    a=p.parse_args();print(json.dumps(build(a.original,a.packed,a.decoded,a.output),indent=2))
