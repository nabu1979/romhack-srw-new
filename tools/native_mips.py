# SPDX-License-Identifier: MIT
"""Independent, deliberately small MIPS-I callback test machine.

This is a host-side synthetic model, not an emulator/game execution. Only the
instruction subset needed by the callback is supported. Loads commit after the
following instruction's reads, and every branch/jump executes its delay slot.
"""
import struct


def signed(value, bits=32):
    return (value & ((1 << bits) - 1)) - ((1 << bits) if value & (1 << (bits - 1)) else 0)


class Machine:
    def __init__(self, code, entry, registers=None):
        self.code = dict(code)
        self.pc, self.next_pc = entry, entry + 4
        self.r = list(registers or range(32))
        self.r[0] = 0
        self.memory = {}
        self.pending_load = None
        self.executed = []
        self.writes = []
        self.load_hazards = []
        self.lo = self.hi = 0

    def put(self, address, value, size=4):
        for i in range(size):
            self.memory[(address + i) & 0xffffffff] = (value >> (i * 8)) & 255

    def get(self, address, size=4):
        address &= 0xffffffff
        if address % size:
            raise ValueError('unaligned memory access')
        return sum(self.memory[address + i] << (i * 8) for i in range(size))

    def step(self):
        pc, w = self.pc, self.code[self.pc]
        self.executed.append(pc)
        op, rs, rt, rd, sa, fn = w >> 26, (w >> 21) & 31, (w >> 16) & 31, (w >> 11) & 31, (w >> 6) & 31, w & 63
        imm = w & 65535
        simm = signed(imm, 16)
        read = set()
        write = {}
        new_load = None
        next_next = (self.next_pc + 4) & 0xffffffff

        def reg(n):
            read.add(n)
            return self.r[n]

        def save(n, value):
            if n:
                write[n] = value & 0xffffffff

        def branch(taken):
            nonlocal next_next
            if taken:
                next_next = (pc + 4 + simm * 4) & 0xffffffff

        if op == 0:
            if fn == 0: save(rd, reg(rt) << sa)
            elif fn == 2: save(rd, reg(rt) >> sa)
            elif fn == 3: save(rd, signed(reg(rt)) >> sa)
            elif fn == 4: save(rd, reg(rt) << (reg(rs) & 31))
            elif fn in (32, 33): save(rd, reg(rs) + reg(rt))
            elif fn in (34, 35): save(rd, reg(rs) - reg(rt))
            elif fn == 36: save(rd, reg(rs) & reg(rt))
            elif fn == 37: save(rd, reg(rs) | reg(rt))
            elif fn == 38: save(rd, reg(rs) ^ reg(rt))
            elif fn == 39: save(rd, ~(reg(rs) | reg(rt)))
            elif fn == 42: save(rd, int(signed(reg(rs)) < signed(reg(rt))))
            elif fn == 43: save(rd, int(reg(rs) < reg(rt)))
            elif fn == 24:
                product = (signed(reg(rs)) * signed(reg(rt))) & 0xffffffffffffffff
                self.lo, self.hi = product & 0xffffffff, product >> 32
            elif fn == 18: save(rd, self.lo)
            elif fn == 16: save(rd, self.hi)
            elif fn == 8: next_next = reg(rs)
            elif fn == 9:
                next_next = reg(rs)
                save(rd, pc + 8)
            else: raise ValueError(f'unsupported SPECIAL {fn}')
        elif op in (2, 3):
            next_next = ((pc + 4) & 0xf0000000) | ((w & 0x3ffffff) << 2)
            if op == 3: save(31, pc + 8)
        elif op == 1:
            if rt == 0: branch(signed(reg(rs)) < 0)
            elif rt == 1: branch(signed(reg(rs)) >= 0)
            else: raise ValueError('unsupported REGIMM')
        elif op == 4: branch(reg(rs) == reg(rt))
        elif op == 5: branch(reg(rs) != reg(rt))
        elif op == 6: branch(signed(reg(rs)) <= 0)
        elif op == 7: branch(signed(reg(rs)) > 0)
        elif op in (8, 9): save(rt, reg(rs) + simm)
        elif op == 10: save(rt, int(signed(reg(rs)) < simm))
        elif op == 11: save(rt, int(reg(rs) < (simm & 0xffffffff)))
        elif op == 12: save(rt, reg(rs) & imm)
        elif op == 13: save(rt, reg(rs) | imm)
        elif op == 14: save(rt, reg(rs) ^ imm)
        elif op == 15: save(rt, imm << 16)
        elif op in (32, 33, 35, 36, 37):
            size = {32: 1, 33: 2, 35: 4, 36: 1, 37: 2}[op]
            value = self.get((reg(rs) + simm) & 0xffffffff, size)
            if op in (32, 33): value = signed(value, size * 8) & 0xffffffff
            new_load = (rt, value)
        elif op in (40, 41, 43):
            size = {40: 1, 41: 2, 43: 4}[op]
            address, value = (reg(rs) + simm) & 0xffffffff, reg(rt)
            self.put(address, value, size)
            self.writes.append((address, size, value & ((1 << (8 * size)) - 1)))
        else: raise ValueError(f'unsupported opcode {op}')
        if self.pending_load:
            n, value = self.pending_load
            if n and n in read: self.load_hazards.append((pc, n))
            if n and n not in write: self.r[n] = value
        for n, value in write.items(): self.r[n] = value
        self.pending_load = new_load
        self.r[0] = 0
        self.pc, self.next_pc = self.next_pc, next_next


def words(blob, address):
    return {address + 4 * i: w[0] for i, w in enumerate(struct.iter_unpack('<I', blob))}


