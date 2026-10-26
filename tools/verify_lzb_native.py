#!/usr/bin/env python3
"""Differentially check LZB against original decoder instructions, not gameplay.

Inputs are a verified private PS-X EXE and one or more private LZB files.
The small MIPS-I model has branch/load delays, but no system timing, caches,
exceptions, concurrent tasks, CD, GPU or SPU. Unsupported instructions fail.
No proprietary code or data is embedded or output by this tool.
"""
import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path

from lzb import decode
from native_mips import Machine, words


VERSIONS = {
    "72062905696ec39575ed3593f3d3a93f6fc330263d7f1328afb76e737ac05a50": {
        "name": "SLPS_005.50", "entry": 0x800DC570,
        "destination": 0x80116370, "metadata": 0x80101C84,
        "decoder_sha256": "2b070d05d7005adc573b522660860d897ffaea08138a752b56a8f435ade8ea1d",
    },
    "6b0a81934f031098e54d3058eddb5623b2f411e9f50f99cf573aaee1fd71b83b": {
        "name": "SLPS_007.87", "entry": 0x800DDF00,
        "destination": 0x8011AE80, "metadata": 0x80106788,
        "decoder_sha256": "24e2037432dfd05aec554b49d03410e9c4251e6b47fd78b06658acf9a40e11c4",
    },
}
RETURN = 0x80FFFFF0
SOURCE = 0x80190000
DECODER_SIZE = 772


class Trace:
    def __init__(self):
        self.count = 0
        self.addresses = Counter()

    def append(self, address):
        self.count += 1
        self.addresses[address] += 1


class Writes:
    def __init__(self, lower, upper, metadata):
        self.lower, self.upper = lower, upper
        self.metadata = metadata
        self.values = {}
        self.count = 0

    def append(self, item):
        address, size, value = item
        self.count += 1
        if address in self.metadata and size == 4:
            self.values[address] = value
        elif not self.lower <= address < address + size <= self.upper:
            raise ValueError(f"unexpected native write at {address:#x}")


def verify(boot: bytes, source: bytes) -> dict:
    digest = hashlib.sha256(boot).hexdigest()
    if digest not in VERSIONS:
        raise ValueError("unrecognized BOOT SHA-256; offsets must not be guessed")
    version = VERSIONS[digest]
    start = version["entry"] - 0x80030000 + 0x800
    code = boot[start:start + DECODER_SIZE]
    if hashlib.sha256(code).hexdigest() != version["decoder_sha256"]:
        raise ValueError("native decoder hash mismatch")
    result = decode(source)
    destination = version["destination"]
    if destination + len(result.data) > SOURCE:
        raise ValueError("synthetic source and destination would overlap")
    expected = dict(zip(range(version["metadata"], version["metadata"] + 20, 4),
                        [destination, SOURCE, destination + len(result.data),
                         SOURCE + len(source), len(result.data)]))
    registers = [0x12340000 + n for n in range(32)]
    registers[0], registers[4], registers[5], registers[31] = 0, SOURCE, destination, RETURN
    machine = Machine(words(code, version["entry"]), version["entry"], registers)
    machine.memory.update({SOURCE + n: value for n, value in enumerate(source)})
    machine.executed = Trace()
    machine.writes = Writes(destination, destination + len(result.data), expected)
    while machine.pc != RETURN:
        if machine.executed.count >= 20_000_000:
            raise ValueError("native decoder instruction budget exceeded")
        machine.step()
    output = bytes(machine.get(destination + n, 1) for n in range(len(result.data)))
    if (output != result.data or machine.r[4] != SOURCE + len(source)
            or machine.r[5] != destination + len(result.data)
            or machine.r[2] != len(result.data)
            or machine.writes.values != expected or machine.pending_load is not None
            or machine.load_hazards):
        raise ValueError("native decoder state differs from host decoder contract")
    return {
        "disc": version["name"], "boot_sha256": digest,
        "decoder_entry": hex(version["entry"]), "decoder_size": DECODER_SIZE,
        "decoder_sha256": version["decoder_sha256"],
        "input_size": len(source), "input_sha256": hashlib.sha256(source).hexdigest(),
        "input_consumed": result.consumed, "output_size": len(output),
        "output_sha256": hashlib.sha256(output).hexdigest(),
        "native_bytes_equal": True, "return_v0": machine.r[2],
        "bookkeeping": {hex(k): hex(v) for k, v in expected.items()},
        "instructions_executed": machine.executed.count,
        "unique_instruction_addresses": len(machine.executed.addresses),
        "load_delay_hazards": len(machine.load_hazards),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("boot", type=Path)
    parser.add_argument("lzb", type=Path, nargs="+")
    args = parser.parse_args()
    boot = args.boot.read_bytes()
    for path in args.lzb:
        print(json.dumps({"file": path.name, **verify(boot, path.read_bytes())}), flush=True)


if __name__ == "__main__":
    main()
