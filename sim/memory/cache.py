"""Fully associative data cache.                      OWNER: P2

Spec (from the project PDF):
  * cache starts empty; only DATA accesses (loads/stores) go through it
  * fully associative; user picks total cache size and block size (bytes)
  * hit  -> hit_latency cycles
  * miss -> hit_latency + miss_penalty cycles, and the block is brought in
  * memory is byte addressed: block_start = addr - addr % block_size
  * an access may span two blocks (e.g. an 8-byte L.D at addr 12 with 16-byte
    blocks): decide how to count that and DOCUMENT it in the report

Decisions for you (write them in the report): replacement policy (LRU suggested),
write policy (write-through + write-allocate is simplest: memory always correct).

How the engines use it:
  1. when a load/store STARTS executing:   cycles = cache.access(addr, size, now)
  2. when it FINISHES:   data = cache.read(addr, size)   or   cache.write(addr, data)
"""
from __future__ import annotations

from sim.memory.memory import Memory
from sim.snapshot import CacheLineView


class DataCache:
    def __init__(self, memory: Memory, cache_size: int, block_size: int,
                 hit_latency: int, miss_penalty: int) -> None:
        self.memory = memory
        self.cache_size = cache_size
        self.block_size = block_size
        self.hit_latency = hit_latency
        self.miss_penalty = miss_penalty
        self.hits = 0
        self.misses = 0
        # TODO P2: your line storage (num_lines = cache_size // block_size)

    def access(self, addr: int, size: int, now: int) -> int:
        """Look up addr..addr+size-1, count hit/miss, bring missing block(s) in.
        Returns the number of cycles this access takes. `now` = current cycle (for LRU)."""
        raise NotImplementedError("P2: cache access")

    def read(self, addr: int, size: int) -> bytes:
        raise NotImplementedError("P2: cache read")

    def write(self, addr: int, data: bytes) -> None:
        raise NotImplementedError("P2: cache write")

    def lines(self) -> list[CacheLineView]:
        """Every line (valid or not) for the GUI."""
        raise NotImplementedError("P2: cache view")
