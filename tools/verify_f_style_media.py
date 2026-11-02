# SPDX-License-Identifier: MIT
"""Verify round-tripped tracks and extract exact trial files for loader models."""
import hashlib,json,shutil
from pathlib import Path
import f_style_inputs as inputs
import new_media as media
from resident_loader import need,sha
from build_mem8_diagnostic import destination

def verify(raw_path,candidate_dir,media_report,output):
 candidate=Path(candidate_dir);build=json.loads((candidate/'BUILD.json').read_text())
 report=json.loads(Path(media_report).read_text());raw=Path(raw_path)
 need(raw.stat().st_size==(media.SECTORS+media.AUDIO_SECTORS)*media.RAW,'exact combined track size')
 track_hashes=[]
 with media.regular(raw)as f:
  stable=media.fingerprint(f)
  for count in (media.SECTORS,media.AUDIO_SECTORS):
   remaining=count*media.RAW;h=hashlib.sha256()
   while remaining:
    b=f.read(min(remaining,1<<20));need(bool(b),'complete track');remaining-=len(b);h.update(b)
   track_hashes.append(h.hexdigest())
  need(track_hashes==[report['output_track1_sha256'],report['output_track2_sha256']],'CHD roundtrip both tracks')
  entries=inputs.inventory(f);blobs={}
  for name,row in build['artifacts'].items():
   iso='SRWNEW.EXE' if name=='NEWBOOT.EXE' else name
   b=inputs.read_asset(f,entries[iso]);need(len(b)==row['bytes'] and sha(b)==row['sha256'],'actual ISO '+iso);blobs[name]=b
  panel=inputs.read_asset(f,entries['BTT/A200_2FF.BIN']);need(sha(panel)==inputs.EXPECTED['BTT/A200_2FF.BIN'],'adopted separate panel')
  cnf=inputs.read_asset(f,entries['SYSTEM.CNF']);need(b'SRWNEW.EXE;1' in cnf,'adopted boot identity')
  need(media.fingerprint(f)==stable,'stable roundtrip input')
 out=destination(output);out.mkdir(parents=True,mode=0o700)
 for name,b in blobs.items():(out/name).write_bytes(b);need((out/name).read_bytes()==b,'actual extracted artifact reread')
 for name in ('contract.json','BUILD.json'):shutil.copyfile(candidate/name,out/name)
 result=dict(schema='new-f-style-actual-media-readback-v1',both_track_sha256=track_hashes,
             artifacts=build['artifacts'],panel_sha256=sha(panel),boot_identity='SRWNEW.EXE',runtime_verified=False)
 (out/'ACTUAL_MEDIA.json').write_text(json.dumps(result,indent=2)+'\n');return result
