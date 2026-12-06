"""Everything the user can set before the simulation starts.

SHARED CONTRACT. The GUI (P6) fills this in; every engine only reads it.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from sim.isa import StationType


def _default_latencies() -> dict[str, int]:
    # Keys match sim.isa.LATENCY_KEY values.
    return {
        "FP_ADD": 2, "FP_SUB": 2, "FP_MUL": 10, "FP_DIV": 40,
        "ADDI": 1, "SUBI": 1, "BRANCH": 1,
    }


def _default_station_sizes() -> dict[StationType, int]:
    return {
        StationType.FP_ADD: 3, StationType.FP_MUL: 2, StationType.INT: 2,
        StationType.LOAD: 3, StationType.STORE: 3,
    }


@dataclass
class SimConfig:
    latencies: dict[str, int] = field(default_factory=_default_latencies)
    station_sizes: dict[StationType, int] = field(default_factory=_default_station_sizes)

    # Data cache (fully associative, byte-addressed memory). Instructions are never cached.
    cache_size: int = 256        # bytes
    block_size: int = 16         # bytes
    hit_latency: int = 1         # cycles for a hit
    miss_penalty: int = 10       # extra cycles added on a miss

    memory_size: int = 4096      # bytes of main memory
    # Preloaded memory: address -> double written as 8 bytes (L.D/S.D friendly).
    initial_memory: dict[int, float] = field(default_factory=dict)

    # Preloaded registers, e.g. {"R1": 0, "R2": 32} and {"F4": 2.5}
    initial_int_regs: dict[str, int] = field(default_factory=dict)
    initial_fp_regs: dict[str, float] = field(default_factory=dict)

    cdb_count: int = 1           # results that can be broadcast per cycle
    issue_width: int = 1         # instructions issued per cycle

    def latency_of(self, key: str) -> int:
        return self.latencies[key]
