# SPDX-License-Identifier: MIT
"""Read-only bounded test fixture access. Never stores extracted game bytes."""
import json
import unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent

def read_original_asset(name):
    if name!='MAP/ANIME.DAT':raise ValueError('Only the audited MAP fixture is allowed')
    identity=ROOT/'private/inputs/main/identity/IDENTITY.json'
    disc=ROOT/'private/inputs/main/disc/original (Track 1).bin'
    if not identity.is_file() or not disc.is_file():
        raise unittest.SkipTest('private original disc/identity unavailable')
    entry=json.loads(identity.read_text())['entries'][name]
    size,lba=entry['size'],entry['lba']
    if not (isinstance(size,int) and isinstance(lba,int) and 0<size<=65536 and lba>=0):
        raise ValueError('Invalid private fixture bounds')
    count=(size+2047)//2048
    if (lba+count)*2352>disc.stat().st_size:raise ValueError('Private fixture outside disc')
    out=bytearray()
    with disc.open('rb') as f:
        for sector in range(lba,lba+count):
            f.seek(sector*2352);s=f.read(2352)
            if (len(s)!=2352 or s[:12]!=b'\0'+b'\xff'*10+b'\0' or s[15]!=2
                or s[16:20]!=s[20:24] or s[18]&32):
                raise ValueError('Private fixture is not Mode2/Form1')
            out.extend(s[24:2072])
    return bytes(out[:size])
