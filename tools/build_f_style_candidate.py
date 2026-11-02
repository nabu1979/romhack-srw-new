# SPDX-License-Identifier: MIT
"""Reproducible private v015 builder; never claims live visual acceptance."""
import argparse,json
from pathlib import Path
from build_mem8_diagnostic import destination
from resident_loader import need,sha,generate as wrapper
import f_style_assets
import f_style_inputs
import f_style_integration

def build(original_path,map_path,v013_raw,f_effect,output):
 original=Path(original_path).read_bytes();map_bytes=Path(map_path).read_bytes()
 adopted,wp,mp=f_style_inputs.read(original,Path(v013_raw))
 effect=Path(f_effect).read_bytes();assets=f_style_assets.extract(effect)
 image,contract,layout=f_style_integration.generate(original,adopted['SLPS_005.50'],map_bytes,mp,wp,assets)
 generated=wrapper(contract)
 blobs={'NEWBOOT.EXE':generated['exe'],'NEWCORE.BIN':image,'SLPS_005.50':adopted['SLPS_005.50'],
        'BGM_SEQ.BIN':adopted['BGM_SEQ.BIN'],'BGM_VAB.BIN':adopted['BGM_VAB.BIN']}
 source={p.name:sha(p.read_bytes())for p in sorted(Path(__file__).parent.glob('*.py'))}
 report=dict(schema='new-f-style-private-build-v1',version='v015',status='UNVERIFIED_LIVE_TRIAL_CANDIDATE',
    runtime_verified=False,visual_equality_verified=False,media_created=False,
    inputs=dict(original_boot=sha(original),original_map=sha(map_bytes),f_effect=sha(effect),v013_track1=f_style_inputs.TRACK1_SHA,f_metadata=f_style_assets.META_SHA),
    source_sha256=source,music_profile=mp,loader_contract=contract,layout=layout,
    artifacts={name:dict(bytes=len(data),sha256=sha(data))for name,data in blobs.items()},
    limits=['Expanded 8MiB RAM; cold boot, no old savestate substitute.',
            'Source/native-instruction/asset checks are not a real GPU, audio or campaign test.',
            'F06 glyph/palette source equality is distinct from live visual/timing equality.',
            'User accepted v013 remains unchanged; v014 has user-reported display failures and is preserved; v015 user acceptance is pending.'])
 out=destination(output);out.mkdir(parents=True,mode=0o700)
 for name,data in blobs.items():(out/name).write_bytes(data);need((out/name).read_bytes()==data,'artifact readback')
 encoded=json.dumps(report,indent=2)+'\n';(out/'BUILD.json').write_text(encoded)
 (out/'contract.json').write_text(json.dumps(contract,indent=2)+'\n')
 need((out/'BUILD.json').read_text()==encoded,'build report readback')
 return report

if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__)
 for n in ('original','map','v013-raw','f-effect','output'):p.add_argument('--'+n,required=True)
 a=p.parse_args();r=build(a.original,a.map,a.v013_raw,a.f_effect,a.output)
 print(json.dumps(dict(status=r['status'],artifacts=r['artifacts']),indent=2))
