#!/usr/bin/env python3
"""Decode Shin SRW LZB streams (main BOOT routine 0x800DC570).

The control bits are MSB first, interleaved with literal/reference bytes.
This is a bounded host-side decoder, not a claim of gameplay validation.
No original game data is included. CLI output must be a new private file.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from dataclasses import dataclass
from pathlib import Path


class LzbError(ValueError):
    """Malformed stream or exceeded output bound."""


@dataclass(frozen=True)
class Result:
    data: bytes
    consumed: int
    literals: int
    short_references: int
    long_references: int


def decode(source: bytes, *, max_output: int = 2 * 1024 * 1024,
           allow_trailing: bool = False) -> Result:
    if max_output < 0:
        raise ValueError("max_output must not be negative")
    position = control = remaining = 0
    out = bytearray()
    literals = short_references = long_references = 0

    def byte() -> int:
        nonlocal position
        if position == len(source):
            raise LzbError(f"truncated stream at byte {position}")
        value = source[position]
        position += 1
        return value

    def bit() -> int:
        nonlocal control, remaining
        if remaining == 0:
            control, remaining = byte(), 8
        value = control >> 7
        control = (control << 1) & 255
        remaining -= 1
        return value

    while True:
        if bit():
            value = byte()
            if len(out) == max_output:
                raise LzbError("output limit exceeded")
            out.append(value)
            literals += 1
            continue
        if bit():
            packed = (byte() << 8) | byte()
            offset, length = (packed >> 3) - 8192, packed & 7
            if length:
                length += 2
            else:
                length = byte()
                if length == 0:
                    if position != len(source) and not allow_trailing:
                        raise LzbError(f"trailing bytes after terminator at {position}")
                    return Result(bytes(out), position, literals,
                                  short_references, long_references)
                length += 1
            long_references += 1
        else:
            length = ((bit() << 1) | bit()) + 2
            offset = byte() - 256
            short_references += 1
        if not -len(out) <= offset < 0:
            raise LzbError(f"reference before output start at byte {position}")
        if len(out) + length > max_output:
            raise LzbError("output limit exceeded")
        # Byte-at-a-time copy deliberately supports overlapping references.
        for _ in range(length):
            out.append(out[offset])


def private_destination(path: Path) -> Path:
    resolved = path.resolve()
    if "private" not in resolved.parts:
        raise ValueError("decoded game data must remain under a private directory")
    return resolved


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--max-output", type=int, default=2 * 1024 * 1024)
    args = parser.parse_args()
    destination = private_destination(args.destination)
    source = args.source.read_bytes()
    result = decode(source, max_output=args.max_output)
    with destination.open("xb") as stream:
        stream.write(result.data)
    print(json.dumps({
        "input_size": len(source), "input_sha256": hashlib.sha256(source).hexdigest(),
        "input_consumed": result.consumed, "output_size": len(result.data),
        "output_sha256": hashlib.sha256(result.data).hexdigest(),
        "literals": result.literals, "short_references": result.short_references,
        "long_references": result.long_references,
    }, indent=2))


if __name__ == "__main__":
    main()
