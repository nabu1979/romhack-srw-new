#!/usr/bin/env python3
"""Offline experimental local-return BOOT candidate; NOT a playable mod or CHD.

No button/control specification, outcome, timing, audio or gameplay validation.
Preserves both original flag tests; redirects only the final conditional target.
"""
import argparse
import hashlib
import json
from pathlib import Path

from verify_battle_guard import create, run_to

BOOT_SHA = '72062905696ec39575ed3593f3d3a93f6fc330263d7f1328afb76e737ac05a50'
MAP_SHA = '32efe62514e7f78bd99c54489b6818c5bb349445f56fa9a4d74fbd3802beeeab'
OFFSET = 0x44846
SIGNATURE_OFFSET = 0x4483C
SIGNATURE = bytes.fromhex('8b0e009208008b010093030008')
LIMITS = ('Synthetic native instruction model only. Prelude, outcomes, rewards, '
          'RNG, CD/GPU/SPU, CPU caches, timing and interrupts untested. '
          'Forces every resident3F visual route to return: no optional input or caller filter. '
          'No button/control specification. Not a playable mod or CHD.')


def require(value, message):
    if not value:
        raise ValueError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def patch_region(region):
    """Small independently testable exact-signature transformation."""
    require(region == SIGNATURE, 'local script signature mismatch')
    result = bytearray(region)
    result[OFFSET - SIGNATURE_OFFSET] = 2
    return bytes(result)


def patch_boot(boot):
    require(digest(boot) == BOOT_SHA, 'unrecognized main BOOT hash')
    changed = bytearray(boot)
    end = SIGNATURE_OFFSET + len(SIGNATURE)
    changed[SIGNATURE_OFFSET:end] = patch_region(boot[SIGNATURE_OFFSET:end])
    require([i for i, (a, b) in enumerate(zip(boot, changed)) if a != b] == [OFFSET],
            'unexpected payload difference')
    return bytes(changed)


def verify(boot, map_bytes):
    candidate = patch_boot(boot)
    require(digest(map_bytes) == MAP_SHA, 'unrecognized main decoded MAP hash')
    cases = []
    for flag14 in (False, True):
        for flag1 in (False, True):
            for ret, nextop, nextip in ((0x80116F99, 0x20, 0x80116F9A),
                                       (0x80117340, 0x0F, 0x80117341)):
                machines = []
                for label, image in (('original', boot), ('candidate', candidate)):
                    condition = 0xA5A5A5A1  # Arbitrary incoming bit, overwritten by native flag14 test.
                    machine = create(image[0x800:], map_bytes, 0x8B, 0x8007403D, condition)
                    machine.put(0x800FDCA8 + 8, ret)
                    if flag14:
                        machine.put(0x800FED61, machine.get(0x800FED61, 1) | 2, 1)
                    if flag1:
                        machine.put(0x800FED60, machine.get(0x800FED60, 1) | 0x40, 1)
                    flags = bytes(machine.get(0x800FED60 + i, 1) for i in range(256))
                    stack = bytes(machine.get(0x800FDCA8 + i, 1) for i in range(16))
                    visual = label == 'original' and not flag14 and not flag1
                    if not visual:
                        run_to(machine, 0x08, 0x80074049)  # Exact stock bytecode return at74048.
                    run_to(machine, 0x7F if visual else nextop,
                           0x8007404A if visual else nextip)
                    require(flags == bytes(machine.get(0x800FED60 + i, 1) for i in range(256)),
                            'event flag storage changed')
                    require(stack == bytes(machine.get(0x800FDCA8 + i, 1) for i in range(16)),
                            'VM return stack bytes changed')
                    require(machine.get(0x800FDCF4) == (3 if visual else 2), 'wrong stack depth')
                    require(not machine.load_hazards, 'native load-delay hazard')
                    allowed = {0x800FDC48, 0x800FDC4C, 0x800FDCFC, 0x800FDCF4, 0x8010174C}
                    require(all(n == 4 and (a in allowed or 0x801FEFC0 <= a < 0x801FF000)
                                for a, n, v in machine.writes), 'unexpected native write')
                    if not visual:
                        require(0x800B72CC in machine.executed, 'native return not executed')
                    machines.append(machine)
                if flag14 or flag1:
                    left, right = machines
                    require(left.r == right.r, 'original return CPU registers differ')
                    require(all(v == right.memory.get(a) for a, v in left.memory.items()
                                if a != 0x80074046), 'original return memory differs')
                expected = 0xA5A5A5A0 if flag14 or flag1 else 0xA5A5A5A1
                require(all(m.get(0x8010174C) == expected for m in machines),
                        'original/candidate transient condition differs')
                cases.append({'flag14': flag14, 'flag1': flag1, 'caller_return': hex(ret),
                              'original_boundary': 'visual' if not flag14 and not flag1 else 'return',
                              'candidate_boundary': 'return', 'condition_equal': True,
                              'entry': 'native flag14 test8B at8007403C; flag1 test follows when14false',
                              'stored_flags_unchanged': True, 'stack_bytes_unchanged': True,
                              'native_return_executed': True,
                              'instructions': [len(m.executed) for m in machines]})
    return candidate, {'kind': 'offline experimental skip BOOT, not runtime verification',
                       'limitations': LIMITS, 'original_boot_sha256': BOOT_SHA,
                       'map_sha256': MAP_SHA, 'candidate_boot_sha256': digest(candidate),
                       'patch': {'file_offset': OFFSET, 'ram_address': '0x80074046',
                                 'before': '03', 'after': '02',
                                 'meaning': 'opcode93 operand +3 -> +2; target stock return80074048'},
                       'model_sha256': digest(Path(__file__).with_name('native_mips.py').read_bytes()),
                       'cases': cases}


def destination(path):
    path = Path(path).resolve()
    require('private' in path.parts and not path.exists(), 'new private output directory required')
    return path


def build(boot_path, map_path, output):
    output = destination(output)
    candidate, report = verify(Path(boot_path).read_bytes(), Path(map_path).read_bytes())
    output.mkdir(parents=True, exist_ok=False)
    with (output / 'BOOT_SKIP_EXPERIMENTAL.bin').open('xb') as f:
        f.write(candidate)
    with (output / 'MANIFEST.json').open('x') as f:
        f.write(json.dumps(report, indent=2) + '\n')
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('boot', type=Path)
    parser.add_argument('decoded_map', type=Path)
    parser.add_argument('private_output', type=Path)
    args = parser.parse_args()
    print(json.dumps(build(args.boot, args.decoded_map, args.private_output), indent=2))
