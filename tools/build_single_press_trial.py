# SPDX-License-Identifier: MIT
"""Build private single-press resident/loader artifacts from exact source images.

No game assets are embedded here. This does not assert live gameplay success.
The media writer separately requires reviewed whole-artifact and plan hashes.
"""
import argparse
import json
from pathlib import Path
from build_mem8_diagnostic import destination
from resident_loader import ORIGINAL_SHA, MEM8_SHA, sha, need, generate as loader
from skip_single_press import contract, generate, HOOKS, STATE, STATE_END

MAP_SHA = '32efe62514e7f78bd99c54489b6818c5bb349445f56fa9a4d74fbd3802beeeab'


def build(original_path, map_path, output):
    original = Path(original_path).read_bytes()
    need(sha(original) == ORIGINAL_SHA, 'Exact original BOOT hash required')
    need(sha(Path(map_path).read_bytes()) == MAP_SHA, 'Exact reviewed MAP hash required')
    target = bytearray(original)
    need(target[0x22f0] == 2, 'SetMem preimage')
    target[0x22f0] = 8
    target = bytes(target)
    need(sha(target) == MEM8_SHA, 'Reviewed MEM8 target')
    core, c = contract(original, target)
    raw, asm = generate()
    wrapper = loader(c)
    blobs = {'NEWBOOT.EXE': wrapper['exe'], 'NEWCORE.BIN': core, 'SLPS_005.50': target}
    report = dict(schema='srw-new-single-press-trial-v1', mode='single_press',
                  input_original_boot_sha256=ORIGINAL_SHA, input_map_sha256=MAP_SHA,
                  artifacts={n:dict(bytes=len(b),sha256=sha(b)) for n,b in blobs.items()},
                  raw_core_bytes=len(raw), core_labels=asm.labels, loader_contract=c,
                  wrapper_code_data_bytes=wrapper['code_data_bytes'],
                  metadata_range=[STATE, STATE_END], hooks=HOOKS,
                  user_tested_base='MEM8 diagnostic reached episode1; user report 1793004846.266839',
                  runtime_verified=False,
                  scope='One known player attack confirmation path; unsupported paths retain native behavior.',
                  operation='Press Square once at the known final attack confirmation; release before animation is allowed.',
                  limits=['Integrated wrapper and skip not gameplay-verified.',
                          'No actor/target or full game outcome-equivalence claim.',
                          'No read/decode cache implemented in this trial.',
                          'Cold boot with expanded RAM; do not reuse old savestates.',
                          'New boot filename may change emulator game identity; preserve existing memory cards.'])
    out = destination(output)
    out.mkdir(parents=True, mode=0o700)
    for n,b in blobs.items(): (out/n).write_bytes(b)
    (out/'BUILD.json').write_text(json.dumps(report,indent=2)+'\n')
    for n,b in blobs.items(): need((out/n).read_bytes()==b, 'Artifact readback')
    return report


if __name__ == '__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--original',required=True); p.add_argument('--map',required=True)
    p.add_argument('--output',required=True)
    a=p.parse_args(); print(json.dumps(build(a.original,a.map,a.output),indent=2))
