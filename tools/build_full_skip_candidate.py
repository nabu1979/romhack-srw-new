# SPDX-License-Identifier: MIT
"""Private wrapper/core builder, not a CHD builder or a gameplay acceptance."""
import argparse,json
from pathlib import Path
from build_mem8_diagnostic import destination
import skip_full_resident as resident
from resident_loader import sha,need,ORIGINAL_SHA,MEM8_SHA,generate as loader

def build(original_path,map_path,output):
    original=Path(original_path).read_bytes()
    need(sha(original)==ORIGINAL_SHA,'Exact original BOOT required')
    target=bytearray(original);need(target[0x22f0]==2,'SetMem preimage');target[0x22f0]=8;target=bytes(target)
    need(sha(target)==MEM8_SHA,'Exact MEM8 target')
    core,contract,manifest=resident.contract(original,target,Path(map_path).read_bytes())
    wrapper=loader(contract)
    blobs={'NEWBOOT.EXE':wrapper['exe'],'NEWCORE.BIN':core,'SLPS_005.50':target}
    report=dict(status='UNVERIFIED_HARDWARE_CANDIDATE',runtime_verified=False,media_created=False,
      original_sha256=ORIGINAL_SHA,map_sha256=resident.MAP_SHA,loader_contract=contract,layout=manifest,
      artifacts={n:dict(bytes=len(b),sha256=sha(b))for n,b in blobs.items()},
      limits=['Cold boot expanded RAM required; old savestates unsupported.',
              'Bounded native models do not establish real GPU or gameplay acceptance.',
              'No read cache, no original game asset embedded in source; no CHD or delivery.'])
    out=destination(output);out.mkdir(parents=True,mode=0o700)
    for n,b in blobs.items():(out/n).write_bytes(b)
    (out/'BUILD.json').write_text(json.dumps(report,indent=2)+'\n')
    for n,b in blobs.items():need((out/n).read_bytes()==b,'Artifact readback')
    need(json.loads((out/'BUILD.json').read_text())==json.loads(json.dumps(report)),'Report readback')
    return report
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('original','map','output'):p.add_argument('--'+n,required=True)
    a=p.parse_args();print(json.dumps(build(a.original,a.map,a.output),indent=2))
