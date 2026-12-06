"""Byte-addressed main memory. SHARED, already implemented."""
from __future__ import annotations

import struct


class Memory:
    def __init__(self, size: int, initial_doubles: dict[int, float] | None = None) -> None:
        self.size = size
        self._bytes = bytearray(size)
        for addr, value in (initial_doubles or {}).items():
            self.write(addr, struct.pack("<d", value))

    def _check(self, addr: int, n: int) -> None:
        if addr < 0 or addr + n > self.size:
            raise IndexError(f"memory access {addr}..{addr + n - 1} outside 0..{self.size - 1}")

    def read(self, addr: int, n: int) -> bytes:
        self._check(addr, n)
        return bytes(self._bytes[addr:addr + n])

    def write(self, addr: int, data: bytes) -> None:
        self._check(addr, len(data))
        self._bytes[addr:addr + len(data)] = data
