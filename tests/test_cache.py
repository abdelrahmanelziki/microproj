"""P2 - data cache."""
import struct

import pytest

from sim.memory.cache import DataCache
from sim.memory.memory import Memory


def make(cache_size=64, block=16, memory=None):
    return DataCache(memory or Memory(256), cache_size, block, hit_latency=1, miss_penalty=10)


def test_first_access_misses_then_hits_same_block():
    c = make()
    assert c.access(0, 8, now=1) == 11
    assert c.access(8, 8, now=2) == 1
    assert (c.hits, c.misses) == (1, 1)


def test_write_then_read():
    c = make()
    c.access(32, 8, now=1)
    c.write(32, b"12345678")
    assert c.read(32, 8) == b"12345678"


def test_lru_eviction():
    c = make(cache_size=32, block=16)          # 2 lines
    c.access(0, 4, 1); c.access(16, 4, 2); c.access(0, 4, 3)
    c.access(32, 4, 4)                           # evicts block 16 (least recently used)
    assert c.access(0, 4, 5) == 1
    assert c.access(16, 4, 6) == 11


def test_starts_empty_with_right_number_of_lines():
    c = make(cache_size=64, block=16)
    views = c.lines()
    assert len(views) == 4
    assert all(not v.valid and v.tag is None and v.block_start is None for v in views)


def test_miss_loads_block_from_memory():
    mem = Memory(256, {40: 2.5})                 # 2.5 stored at bytes 40..47
    c = make(memory=mem)
    c.access(40, 8, now=3)
    line = [v for v in c.lines() if v.valid][0]
    assert line.tag == 2 and line.block_start == 32   # 40 // 16 = 2
    assert line.last_used == 3
    assert line.data == mem.read(32, 16)
    assert struct.unpack("<d", c.read(40, 8))[0] == 2.5


def test_access_spanning_two_blocks():
    c = make()
    assert c.access(12, 8, now=1) == 1 + 2 * 10  # blocks 0 and 1 both missing
    assert (c.hits, c.misses) == (0, 1)          # one access = one miss
    assert c.access(12, 8, now=2) == 1           # both present now
    assert c.access(28, 8, now=3) == 11          # block 1 present, block 2 missing


def test_write_through_updates_memory():
    mem = Memory(256)
    c = make(memory=mem)
    c.access(64, 4, now=1)
    c.write(64, b"abcd")
    assert mem.read(64, 4) == b"abcd"            # memory always correct
    view = [v for v in c.lines() if v.valid][0]
    assert view.data[0:4] == b"abcd"             # cached copy updated too


def test_read_after_block_was_evicted_comes_from_memory():
    c = make(cache_size=16, block=16)            # 1 line
    c.access(0, 4, 1)
    c.write(0, b"wxyz")
    c.access(16, 4, 2)                           # evicts block 0
    assert c.read(0, 4) == b"wxyz"


def test_lru_order_within_same_cycle():
    c = make(cache_size=32, block=16)
    c.access(0, 4, 5); c.access(16, 4, 5)        # same cycle, 0 used first
    c.access(32, 4, 5)                           # must evict block 0
    assert c.access(16, 4, 6) == 1
    assert c.access(0, 4, 7) == 11


def test_out_of_range_access_raises():
    c = make()
    with pytest.raises(IndexError):
        c.access(252, 8, now=1)


def test_bad_sizes_rejected():
    with pytest.raises(ValueError):
        make(cache_size=8, block=16)
