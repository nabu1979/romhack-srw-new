# SPDX-License-Identifier: MIT
"""Bounded generated-MIPS cache-reset wiring/ABI audit; metadata-only report.
Run with PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=tools from repository root.
No production, media, raw RAM, game asset, or Git writes.
"""
import contextlib, hashlib, io, json, sys, unittest
from collections import defaultdict
from pathlib import Path
from native_mips import Machine, words
from skip_full_resident import generate
import skip_single_press_v2 as old
from skip_core import IP, OPCODE, OVERLAY
from map_asset_decode_cache import VALID, BUSY
from test_map_asset_decode_cache import CacheTests
from test_map_asset_preflight import BOOT_SHA, PREFIX_SHA
ROOT = Path(__file__).resolve().parents[3]
EXPECTED = '7073ac0b7380aad40e60aec425576e63f6566790432b8638846a14f3122f5e4f'
OUT = ROOT/'private/research/battle/ASSET_CACHE_RESET_WIRING_AUDIT.json'

def hashes():
    paths = {Path(m.__file__).resolve() for m in tuple(sys.modules.values())
             if getattr(m, '__file__', None) and str(m.__file__).endswith('.py')}
    paths = {p for p in paths if p.is_relative_to(ROOT/'tools')}
    paths.add(Path(__file__).resolve())
    return {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(paths)}

def main():
    before = hashes()
    blob, manifest = generate()
    assert manifest['code_sha256'] == EXPECTED
    components, addresses = manifest['components'], manifest['addresses']
    rows = []
    for hook in ('dispatch', 'root', 'restore'):
        for busy in (0, 1):
            def run(wrapped):
                entry = components['postcommit_dispatch' if wrapped else 'receipt_bridge']['labels'][hook]
                m = Machine(words(blob, 0x80200000), entry)
                m.memory = defaultdict(int)  # Declared synthetic zero baseline.
                m.r = [0x13570000+i*17 for i in range(32)]
                m.r[0], m.r[29], m.r[31] = 0, 0x801FF000, 0x800B1234
                m.hi, m.lo = 0xFA123456, 0xAB789ABC
                for p, v in ((IP, 0x80118000), (OPCODE, 0x22), (OVERLAY, 1),
                             (manifest['ready_address'], 1), (manifest['map_epoch_address'], 11),
                             (0x8007253C, 0x80116370), (old.STATE+old.GEN, 7),
                             (addresses['asset_cache']+VALID, 1),
                             (addresses['asset_cache']+BUSY, busy)):
                    m.put(p, v)
                for p in range(addresses['pristine'], addresses['pristine']+43136, 4):
                    m.put(p, p ^ 0x27182818)
                stop = old.HOOKS[hook][0]+8
                for _ in range(3000):
                    if m.pc == stop:
                        break
                    m.step()
                else:
                    raise AssertionError('instruction budget')
                return m
            baseline, wrapped = run(False), run(True)
            assert (baseline.r, baseline.hi, baseline.lo, baseline.pending_load) == (
                wrapped.r, wrapped.hi, wrapped.lo, wrapped.pending_load)
            def allowed_difference(p):
                return (0x801FEE00 <= p < 0x801FF000 or
                        addresses['join_token'] <= p < addresses['join_token']+128 or
                        addresses['join_resources'] <= p < addresses['join_resources']+144 or
                        addresses['asset_cache'] <= p < addresses['asset_cache']+4)
            assert all(baseline.memory[p] == wrapped.memory[p]
                       for p in set(baseline.memory)|set(wrapped.memory)
                       if not allowed_difference(p))
            assert wrapped.get(addresses['asset_cache']+VALID) == int(hook == 'dispatch')
            assert wrapped.get(addresses['asset_cache']+BUSY) == busy
            assert wrapped.get(old.STATE+old.GEN) == 7+int(hook != 'dispatch')
            assert wrapped.get(manifest['map_epoch_address']) == 11
            calls = wrapped.executed.count(components['asset_decode_cache']['labels']['reset'])
            assert calls == int(hook != 'dispatch')
            assert not wrapped.load_hazards
            assert not any(addresses['pristine'] <= p < addresses['pristine']+43136
                           for p, n, v in wrapped.writes)
            rows.append(dict(hook=hook, cache_busy=busy,
                cache_valid_after=wrapped.get(addresses['asset_cache']),
                original_GEN_after=wrapped.get(old.STATE+old.GEN), MAP_epoch_after=11,
                real_cache_reset_calls=calls, all_GPR_HI_LO_pending_load_equal=True,
                nonowned_memory_equal=True, pristine_writes=0, load_hazards=0,
                instruction_counts=[len(baseline.executed), len(wrapped.executed)]))
    test_names = ['test_cold_warm_and_miss_addon', 'test_busy_and_arguments',
                  'test_explicit_reset_retains_busy_and_nested_context_change']
    log = io.StringIO()
    with contextlib.redirect_stdout(log):
        result = unittest.TextTestRunner(stream=log, verbosity=1).run(
            unittest.TestSuite(CacheTests(name) for name in test_names))
    assert result.wasSuccessful() and result.testsRun == 3 and not result.skipped
    after = hashes()
    assert before == after, 'source changed during audit'
    assert generate()[1]['code_sha256'] == EXPECTED
    report = dict(status='PASS bounded source/native-instruction model',
        core_sha256=EXPECTED, source_sha256=before, source_stable_during_audit=True,
        fixture='Synthetic zero metadata, benign unknown VM opcode, token inactive, cache VALID1/BUSY0or1; actual generated helpers and existing bridge/native preimages; stop at native hook+8.',
        cases=rows, native_tests=dict(names=test_names, methods=3, skipped=0,
            success=True, log=log.getvalue(), original_BOOT_sha256=BOOT_SHA,
            original_asset_prefix_sha256=PREFIX_SHA),
        limits=['No real input, complete MAP loader, hardware GPU/CD/IRQ, save/load or walltime acceptance.',
                'ABI cases model declared memory and ordinary stack; no concurrent decoder execution.',
                'Three reused tests execute exact original decoder and generated CRC/MISS code with private verified inputs; no assets or raw RAM emitted.',
                'Instruction savings are model counts, not walltime or cache hit-rate measurements.',
                'No production or media modifications; only this self-authored audit and metadata JSON are written.'])
    OUT.write_text(json.dumps(report, indent=2)+'\n')
    print(str(OUT.relative_to(ROOT)))
    print(hashlib.sha256(OUT.read_bytes()).hexdigest())

if __name__ == '__main__':
    main()
