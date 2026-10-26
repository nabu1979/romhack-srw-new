#!/usr/bin/env python3
"""Build a private, single-instruction SetMem(8) diagnostic for exact main media.

NOT a finished playable mod; does not add battle skip or a RAM cache.
Originals remain read-only. No output is overwritten. CHD creation is separate.
"""
import argparse
import hashlib
import json
import shutil
from pathlib import Path

from inspect_disc import inspect
from xa_sector import regenerated, validate_sector

TRACK1_SHA = "efc65e158032775b711293030f3ac2cd3b48d0c09704accd2dfe25c68b1d909b"
TRACK2_SHA = "2fbf5a94ffc8b475741529c4a95d580c937ca37db31db227e0d6c7a917a1e95f"
BOOT_SHA = "72062905696ec39575ed3593f3d3a93f6fc330263d7f1328afb76e737ac05a50"
TRACK1_SIZE, TRACK2_SIZE = 650139840, 32104800
BOOT_LBA, BOOT_OFFSET = 24, 0x22F0
PATCH_LBA = BOOT_LBA + BOOT_OFFSET // 2048
SECTOR_OFFSET = 24 + BOOT_OFFSET % 2048
BEFORE, AFTER = bytes.fromhex("02000434"), bytes.fromhex("08000434")
STEM = "SRW_NEW_MEM8_DIAGNOSTIC_v001"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha256(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def destination(path):
    path = Path(path).resolve()
    require("private" in path.parts and not path.exists(), "new private output directory required")
    return path


def patch_sector(original, lba=PATCH_LBA):
    require(lba == PATCH_LBA, "unexpected patch sector")
    validate_sector(original, lba)
    require(original[SECTOR_OFFSET:SECTOR_OFFSET + 4] == BEFORE,
            "SetMem argument instruction does not match original")
    modified = bytearray(original)
    modified[SECTOR_OFFSET:SECTOR_OFFSET + 4] = AFTER
    result = regenerated(modified)
    validate_sector(result, lba)
    expected = bytearray(original[24:2072])
    expected[BOOT_OFFSET % 2048:BOOT_OFFSET % 2048 + 4] = AFTER
    require(result[24:2072] == expected, "unexpected logical payload change")
    require(result[:24] == original[:24], "sector header changed")
    return result


def verify_difference(original, candidate, expected_offsets):
    found = []
    position = 0
    with Path(original).open("rb") as a, Path(candidate).open("rb") as b:
        while True:
            left, right = a.read(1024 * 1024), b.read(1024 * 1024)
            require(len(left) == len(right), "track length changed")
            if not left:
                break
            if left != right:
                found.extend(position + i for i, (x, y) in enumerate(zip(left, right)) if x != y)
                require(len(found) <= len(expected_offsets), "too many changed bytes")
            position += len(left)
    require(found == expected_offsets, "change outside exact payload/parity whitelist")
    return found


def build(track1, track2, out):
    track1, track2 = Path(track1).resolve(strict=True), Path(track2).resolve(strict=True)
    out = destination(out)
    require(track1.stat().st_size == TRACK1_SIZE and sha256(track1) == TRACK1_SHA,
            "unknown main Track 1; exact original required")
    require(track2.stat().st_size == TRACK2_SIZE and sha256(track2) == TRACK2_SHA,
            "unknown audio Track 2; exact original required")
    with track1.open("rb") as stream:
        stream.seek(PATCH_LBA * 2352)
        original_sector = stream.read(2352)
    changed_sector = patch_sector(original_sector)
    changes = [PATCH_LBA * 2352 + i for i, (x, y) in enumerate(zip(original_sector, changed_sector)) if x != y]
    out.mkdir(parents=True)
    identity = inspect(track1, out / "original-identity")
    require(identity["boot"]["sha256"] == BOOT_SHA and identity["boot"]["name"] == "SLPS_005.50",
            "BOOT identity mismatch")
    require(identity["entries"]["SLPS_005.50"]["lba"] == BOOT_LBA, "BOOT extent mismatch")
    new1, new2 = out / f"{STEM} (Track 1).bin", out / f"{STEM} (Track 2).bin"
    for source, target in ((track1, new1), (track2, new2)):
        with source.open("rb") as a, target.open("xb") as b:
            shutil.copyfileobj(a, b, 4 * 1024 * 1024)
    with new1.open("r+b") as stream:
        stream.seek(PATCH_LBA * 2352)
        stream.write(changed_sector)
    verify_difference(track1, new1, changes)
    require(sha256(new2) == TRACK2_SHA, "audio changed")
    expected_boot = bytearray((out / "original-identity/BOOT.bin").read_bytes())
    require(expected_boot[BOOT_OFFSET:BOOT_OFFSET + 4] == BEFORE, "BOOT instruction mismatch")
    expected_boot[BOOT_OFFSET:BOOT_OFFSET + 4] = AFTER
    candidate = inspect(new1, out / "candidate-identity")
    expected_boot_sha = hashlib.sha256(expected_boot).hexdigest()
    require(candidate["boot"]["sha256"] == expected_boot_sha, "candidate BOOT mismatch")
    cue = (f'FILE "{new1.name}" BINARY\n  TRACK 01 MODE2/2352\n    INDEX 01 00:00:00\n'
           f'FILE "{new2.name}" BINARY\n  TRACK 02 AUDIO\n    INDEX 00 00:00:00\n    INDEX 01 00:02:00\n')
    (out / f"{STEM}.cue").write_text(cue)
    report = {
        "schema": "srw-new-mem8-diagnostic-v001",
        "status": "DIAGNOSTIC ONLY: no battle skip/cache; gameplay unverified; CHD not yet built",
        "source": {"track1_sha256": TRACK1_SHA, "track2_sha256": TRACK2_SHA, "boot_sha256": BOOT_SHA},
        "candidate": {"track1_sha256": sha256(new1), "track2_sha256": sha256(new2),
                      "boot_sha256": expected_boot_sha},
        "patch": {"ram_address": "0x80031AF0", "boot_file_offset": BOOT_OFFSET,
                  "sector_lba": PATCH_LBA, "raw_track_offset": PATCH_LBA * 2352 + SECTOR_OFFSET,
                  "before_hex": BEFORE.hex(), "after_hex": AFTER.hex(),
                  "meaning": "native SetMem call delay slot: ori a0,zero,2 -> ori a0,zero,8",
                  "logical_payload_changed_bytes": 1, "raw_changed_offsets": changes,
                  "edc_ecc_regenerated": True},
        "checks": {"full_original_hashes": True, "full_track_diff_whitelisted": True,
                   "original_sector_edc_ecc": True, "candidate_sector_edc_ecc": True,
                   "audio_identical": True, "candidate_boot_exact": True},
    }
    (out / "PATCH.json").write_text(json.dumps(report, indent=2) + "\n")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("track1", type=Path)
    parser.add_argument("track2", type=Path)
    parser.add_argument("private_output", type=Path)
    args = parser.parse_args()
    print(json.dumps(build(args.track1, args.track2, args.private_output), indent=2))
