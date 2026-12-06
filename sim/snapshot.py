"""What the GUI shows for one cycle. SHARED CONTRACT between engines and GUI.

Every engine (Tomasulo and regular pipeline) returns a Snapshot after each cycle.
The GUI never touches engine internals: it only reads Snapshots.
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class RegisterView:
    name: str
    value: int | float
    qi: str | None = None


@dataclass
class StationView:
    """One row of a reservation station or load/store buffer."""
    tag: str                     # e.g. "A1", "M2", "I1", "L1", "S3"
    busy: bool
    op: str = ""
    vj: object = None
    vk: object = None
    qj: str | None = None
    qk: str | None = None
    address: int | None = None   # A field for loads/stores
    remaining: int | None = None # cycles left in execution, None if not executing
    instruction: str = ""


@dataclass
class TimelineRow:
    """One issued (dynamic) instruction and the cycles of each step."""
    seq: int                     # issue order, unique per issued instance
    pc: int
    text: str
    iteration: int = 0           # how many times this pc was issued before
    issue: int | None = None
    exec_start: int | None = None
    exec_end: int | None = None
    write: int | None = None
    flushed: bool = False
    note: str = ""               # e.g. "cache miss", "waiting on S1 (address clash)"


@dataclass
class CacheLineView:
    valid: bool
    tag: int | None
    block_start: int | None      # first byte address of the block
    data: bytes = b""
    last_used: int = 0           # for LRU display


@dataclass
class Snapshot:
    cycle: int
    done: bool
    timeline: list[TimelineRow] = field(default_factory=list)
    stations: dict[str, list[StationView]] = field(default_factory=dict)  # "FP_ADD" -> rows
    int_regs: list[RegisterView] = field(default_factory=list)
    fp_regs: list[RegisterView] = field(default_factory=list)
    cache: list[CacheLineView] = field(default_factory=list)
    cache_hits: int = 0
    cache_misses: int = 0
    queue: list[str] = field(default_factory=list)      # instructions waiting to issue
    cdb: list[str] = field(default_factory=list)        # e.g. ["M1 -> 12.5"] broadcast this cycle
    predictor: dict[int, str] = field(default_factory=dict)  # branch pc -> "10 (weakly taken)"
    pipeline: dict[str, str] = field(default_factory=dict)   # regular-pipeline mode: stage -> instr
    log: list[str] = field(default_factory=list)        # human-readable events this cycle
