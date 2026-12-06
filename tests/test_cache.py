"""P2 - data cache."""
from sim.memory.cache import DataCache
from sim.memory.memory import Memory


def make(cache_size=64, block=16):
    return DataCache(Memory(256), cache_size, block, hit_latency=1, miss_penalty=10)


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
