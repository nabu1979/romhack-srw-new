#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Read-only DuckStation v82 state inspection; private RAM outputs optional.

The user-provided state is never modified. No emulator or game code is run.
The Bus RAM offset is accepted only when the independently generated, immutable expected resident
core hash matches all 64 KiB, avoiding a magic-marker-only RAM identification claim.
Do not commit input states, decoded payloads or RAM dumps.
"""
import argparse,hashlib,json,struct
from pathlib import Path
import zstandard
V003_CORE_SHA256="56cae7abda102bd4707aa604783f850baf928f49e5acbf9a9eba04bb7f0e1288"

SOURCE='https://github.com/stenzek/duckstation/blob/master/src/core/save_state_version.h'
BUS_SOURCE='https://github.com/stenzek/duckstation/blob/master/src/core/bus.cpp'
def inspect(path,private_output=None,expected_core_sha256=V003_CORE_SHA256):
    raw=Path(path).read_bytes(); magic,version=struct.unpack_from('<II',raw)
    if magic!=0x43435544 or version!=82:raise ValueError('Only observed DuckStation v82 is supported')
    fields=struct.unpack_from('<12I',raw,168)
    compression,packed_size,plain_size,offset=fields[-4:]
    if compression!=2 or plain_size>32*1024*1024 or offset+packed_size!=len(raw):raise ValueError('Invalid/unsupported state data bounds')
    plain=zstandard.ZstdDecompressor().decompress(raw[offset:],max_output_size=plain_size)
    if len(plain)!=plain_size:raise ValueError('Decoded size mismatch')
    marker=b'\x03\0\0\0Bus'; positions=[];start=0
    while True:
        start=plain.find(marker,start)
        if start<0:break
        positions.append(start);start+=1
    matches=[]
    for marker_pos in positions:
        pos=marker_pos+len(marker)
        if pos+64>len(plain):continue
        size=struct.unpack_from('<I',plain,pos)[0]
        # v82 Bus::DoState: u32 RAM size, then five arrays of three s32 timings.
        ram_offset=pos+4+5*3*4
        if size!=8*1024*1024 or ram_offset+size>len(plain):continue
        ram=plain[ram_offset:ram_offset+size]
        if hashlib.sha256(ram[0x200000:0x210000]).hexdigest()==expected_core_sha256:matches.append((ram_offset,ram))
    if len(matches)!=1:raise ValueError('RAM identification/core identity not unique')
    ram_offset,ram=matches[0]
    if private_output:Path(private_output).write_bytes(ram)
    return dict(state_sha256=hashlib.sha256(raw).hexdigest(),state_bytes=len(raw),format_version=version,
        decoded_bytes=len(plain),ram_offset=ram_offset,ram_bytes=len(ram),
        ram_sha256=hashlib.sha256(ram).hexdigest(),resident_core_sha256=hashlib.sha256(ram[0x200000:0x210000]).hexdigest(),
        core_identity='SHA256 over all 65536 resident bytes matches immutable expected core',
        sources=[SOURCE,BUS_SOURCE],limitations=['Does not resume emulator or establish state timing at opcode93.','No VRAM/GPU, physical I/O or game acceptance is inferred.'])
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('state');ap.add_argument('--private-ram-output');args=ap.parse_args()
    print(json.dumps(inspect(args.state,args.private_ram_output),indent=2))
