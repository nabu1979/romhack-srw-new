# SPDX-License-Identifier: MIT
"""Build private single-press v002 repair artifacts; no decode-cache changes.

No game assets are embedded here. This does not assert live gameplay success.
The media writer separately requires reviewed whole-artifact and plan hashes.
"""
import argparse
import json
from pathlib import Path
from build_mem8_diagnostic import destination
from resident_loader import ORIGINAL_SHA, MEM8_SHA, sha, need, generate as loader
from skip_single_press_v2 import contract, generate, HOOKS, STATE, STATE_END, PLAYER_HOOK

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
    report = dict(schema='srw-new-single-press-repair-v2', mode='single_press_v2',
                  input_original_boot_sha256=ORIGINAL_SHA, input_map_sha256=MAP_SHA,
                  artifacts={n:dict(bytes=len(b),sha256=sha(b)) for n,b in blobs.items()},
                  raw_core_bytes=len(raw), core_labels=asm.labels, loader_contract=c,
                  wrapper_code_data_bytes=wrapper['code_data_bytes'],
                  metadata_range=[STATE, STATE_END], hooks=HOOKS, player_dispatch_hook=PLAYER_HOOK,
                  fixes=['Player opcode21 accepts fresh Square as native Circle confirmation in two authenticated caller contexts.',
                         'Per-battle stack anchor retains request through original preparation/scenario child scripts.',
                         'Unrelated native93 does not consume an owned request; intended3F decision consumes once.'],
                  regression_report='user1793010347.131739: moved attack Square did not start; user1793010465.205799: counterattack started but did not skip',
                  user_tested_base='MEM8 diagnostic reached episode1; user report 1793004846.266839',
                  runtime_verified=False,
                  scope='Two original player confirmation caller modes plus original counter confirmation; only owned VM continuation and native3F guard. Unsupported contexts retain native behavior.',
                  operation='Press Square once at supported final player/counter attack confirmation; release before animation is allowed.',
                  limits=['v002 repair not gameplay-verified; v001 user-reported failures are not treated as success.',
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
