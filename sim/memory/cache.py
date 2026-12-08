"""Fully associative data cache.                      OWNER: P2

Spec (from the project PDF):
  * cache starts empty; only DATA accesses (loads/stores) go through it
  * fully associative; user picks total cache size and block size (bytes)
  * hit  -> hit_latency cycles
  * miss -> hit_latency + miss_penalty cycles, and the block is brought in
  * memory is byte addressed: block_start = addr - addr % block_size
  * an access may span two blocks (e.g. an 8-byte L.D at addr 12 with 16-byte
    blocks): decide how to count that and DOCUMENT it in the report

How the engines use it:
  1. when a load/store STARTS executing:   cycles = cache.access(addr, size, now)
  2. when it FINISHES:   data = cache.read(addr, size)   or   cache.write(addr, data)

------------------------------------------------------------------------------
DESIGN DECISIONS (copy these into the P2 report section)
------------------------------------------------------------------------------
Addressing (fully associative):
  * number of lines  = cache_size // block_size
  * block number     = addr // block_size        (this is the TAG)
  * offset in block  = addr %  block_size
  * block_start      = tag * block_size
  There is no index field: a block can go in ANY line, so a lookup compares the
  tag against every valid line.

Hit / miss rule:
  * One access = one hit or one miss in the counters.
  * An access touches every block from addr to addr+size-1 (usually 1 block,
    2 blocks if it crosses a block boundary).
  * HIT  if all touched blocks are already in the cache -> hit_latency cycles.
  * MISS if any touched block is missing -> hit_latency + miss_penalty for EACH
    missing block (each missing block is a separate transfer from memory).
    Example: 8-byte L.D at addr 12, 16-byte blocks, both blocks missing:
    1 + 2*10 = 21 cycles, counted as 1 miss.

Placement / replacement:
  * A missing block goes into the first invalid (empty) line.
  * If the cache is full, the Least Recently Used line is evicted.
  * "Used" means accessed by access(). Each line remembers the cycle it was last
    used (shown in the GUI) plus a running counter, so two accesses in the
    same cycle are still ordered correctly.

Write policy: write-through + write-allocate.
  * write-allocate: a store that misses brings the block in (in access()),
    exactly like a load.
  * write-through: write() always updates main memory, and also the cached
    copy if the block is present. So memory is always correct, and no dirty
    bits or write-backs on eviction are needed.

Between access() and read()/write() other accesses may evict the block.
That is still correct: read() takes bytes from the cache when the block is
there and from memory otherwise (memory is always up to date because of
write-through), and write() always goes to memory.
"""
from __future__ import annotations

from sim.memory.memory import Memory
from sim.snapshot import CacheLineView


class CacheLine:
    """One line (slot) of the cache."""

    def __init__(self) -> None:
        self.valid = False
        self.tag: int | None = None      # block number = addr // block_size
        self.data = bytearray()          # copy of the block's bytes
        self.last_used = 0               # cycle of the last access (for the GUI)
        self.order = 0                   # global access counter (for LRU)


class DataCache:
    def __init__(self, memory: Memory, cache_size: int, block_size: int,
                 hit_latency: int, miss_penalty: int) -> None:
        if block_size <= 0 or cache_size < block_size:
            raise ValueError("cache size must be at least one block, block size > 0")
        self.memory = memory
        self.cache_size = cache_size
        self.block_size = block_size
        self.hit_latency = hit_latency
        self.miss_penalty = miss_penalty
        self.hits = 0
        self.misses = 0
        self.num_lines = cache_size // block_size
        self._lines = [CacheLine() for _ in range(self.num_lines)]
        self._counter = 0                # increases on every use, decides LRU

    # ---- addressing helpers -------------------------------------------------

    def _blocks_touched(self, addr: int, size: int) -> list[int]:
        """Block numbers (tags) covering bytes addr .. addr+size-1."""
        first = addr // self.block_size
        last = (addr + size - 1) // self.block_size
        return list(range(first, last + 1))

    def _find(self, tag: int) -> CacheLine | None:
        """Fully associative lookup: compare the tag with every valid line."""
        for line in self._lines:
            if line.valid and line.tag == tag:
                return line
        return None

    def _touch(self, line: CacheLine, now: int) -> None:
        self._counter += 1
        line.order = self._counter
        line.last_used = now

    def _bring_in(self, tag: int, now: int) -> CacheLine:
        """Load block `tag` from memory into an empty line, or evict the LRU line."""
        empty = [line for line in self._lines if not line.valid]
        line = empty[0] if empty else min(self._lines, key=lambda l: l.order)
        start = tag * self.block_size
        length = min(self.block_size, self.memory.size - start)  # last block may be short
        line.valid = True
        line.tag = tag
        line.data = bytearray(self.memory.read(start, length))
        self._touch(line, now)
        return line

    # ---- interface used by the engines --------------------------------------

    def access(self, addr: int, size: int, now: int) -> int:
        """Look up addr..addr+size-1, count hit/miss, bring missing block(s) in.
        Returns the number of cycles this access takes. `now` = current cycle (for LRU)."""
        if addr < 0 or addr + size > self.memory.size:
            raise IndexError(f"data access {addr}..{addr + size - 1} outside memory")
        missing = 0
        for tag in self._blocks_touched(addr, size):
            line = self._find(tag)
            if line is None:
                missing += 1
                self._bring_in(tag, now)
            else:
                self._touch(line, now)
        if missing == 0:
            self.hits += 1
            return self.hit_latency
        self.misses += 1
        return self.hit_latency + missing * self.miss_penalty

    def read(self, addr: int, size: int) -> bytes:
        """Bytes addr..addr+size-1: from the cached block if present, else memory."""
        out = bytearray()
        for a in range(addr, addr + size):
            line = self._find(a // self.block_size)
            if line is not None:
                out.append(line.data[a % self.block_size])
            else:
                out += self.memory.read(a, 1)
        return bytes(out)

    def write(self, addr: int, data: bytes) -> None:
        """Write-through: memory is always updated; the cached copy too if present."""
        self.memory.write(addr, data)
        for i, byte in enumerate(data):
            a = addr + i
            line = self._find(a // self.block_size)
            if line is not None:
                line.data[a % self.block_size] = byte

    def lines(self) -> list[CacheLineView]:
        """Every line (valid or not) for the GUI."""
        views = []
        for line in self._lines:
            if line.valid:
                views.append(CacheLineView(valid=True, tag=line.tag,
                                           block_start=line.tag * self.block_size,
                                           data=bytes(line.data), last_used=line.last_used))
            else:
                views.append(CacheLineView(valid=False, tag=None, block_start=None))
        return views
