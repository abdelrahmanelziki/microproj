"""Shared Tomasulo machine state. SHARED CONTRACT between P3 (front end) and P4 (back end).

Cycle rules everyone follows (the engine calls the stages in this order each cycle):
    1. backend.write_back(state)   results that finished executing in an EARLIER cycle
                                   go on the CDB; waiting stations and registers capture them
    2. backend.execute(state)      start / continue execution
    3. frontend.issue(state)       issue the next instruction(s)

So with these fields:
  * an entry issued in cycle N has issue_cycle = N and may start executing in N+1
  * an operand captured from the CDB in cycle N sets ready_cycle = N, so the entry
    may start executing in N+1 (check `entry.ready_cycle < state.cycle`)
  * an entry whose exec_end = N writes back in cycle N+1 at the earliest
  * an entry with blocked_by_branch set must NOT start executing (no speculation)
  * a station freed by write-back in cycle N can take a new instruction in N+1, not N
  * address clash known at issue (base register ready): the load/store is NOT issued while an
    older load/store to an overlapping address is pending (load after store, store after
    load or store). It issues the cycle after that one writes back. Unknown address at issue:
    it issues, and the back end blocks it at execute instead.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from sim.config import SimConfig
from sim.isa import Instruction, StationType
from sim.memory.memory import Memory
from sim.registers import RegisterFile
from sim.snapshot import TimelineRow

TAG_PREFIX: dict[StationType, str] = {
    StationType.FP_ADD: "A", StationType.FP_MUL: "M", StationType.INT: "I",
    StationType.LOAD: "L", StationType.STORE: "S",
}


@dataclass
class StationEntry:
    tag: str
    type: StationType
    busy: bool = False
    instr: Instruction | None = None
    seq: int = -1                    # issue order == index into state.timeline
    vj: int | float | None = None    # value of first operand (base reg for loads/stores)
    vk: int | float | None = None    # value of second operand (value to store for stores)
    qj: str | None = None            # tag producing vj, None if vj is ready
    qk: str | None = None
    address: int | None = None       # A: offset at issue, effective address once computed
    issue_cycle: int = 0
    ready_cycle: int = 0             # cycle the last operand arrived
    remaining: int | None = None     # cycles left; None = not started
    exec_start: int | None = None
    exec_end: int | None = None
    result: int | float | bool | None = None  # value, or taken/not-taken for branches
    blocked_by_branch: str | None = None      # tag of an unresolved earlier branch

    def clear(self) -> None:
        tag, typ = self.tag, self.type
        self.__init__(tag, typ)  # type: ignore[misc]

    @property
    def operands_ready(self) -> bool:
        return self.qj is None and self.qk is None


class TomasuloState:
    def __init__(self, program: list[Instruction], config: SimConfig,
                 memory: Memory, cache, regs: RegisterFile) -> None:
        self.program = program
        self.config = config
        self.memory = memory
        self.cache = cache                  # sim.memory.cache.DataCache (or testing.FakeCache)
        self.regs = regs
        self.stations: dict[StationType, list[StationEntry]] = {
            t: [StationEntry(f"{TAG_PREFIX[t]}{i + 1}", t) for i in range(config.station_sizes[t])]
            for t in StationType
        }
        self.cycle = 0
        self.pc = 0                          # next pc to issue; owned by the front end
        self.timeline: list[TimelineRow] = []
        self.cdb_this_cycle: list[str] = []  # filled by write_back, shown in the GUI
        self.log: list[str] = []             # free-text events for this cycle
        self.predictor = None                # set by the front end (has .snapshot())
        self.busy_at_cycle_start: set[str] = set()   # tags busy when this cycle began
        # loads/stores that wrote back: (cycle, first byte, end, is_store). One that wrote
        # back THIS cycle still blocks an address-clashing issue until next cycle.
        self.mem_done_this_cycle: list[tuple[int, int, int, bool]] = []

    # --- helpers both sides can use ---
    def free_entry(self, typ: StationType) -> StationEntry | None:
        """A free station. One freed THIS cycle (by its write-back) is reused only next cycle."""
        return next((e for e in self.stations[typ]
                     if not e.busy and e.tag not in self.busy_at_cycle_start), None)

    def entries(self) -> list[StationEntry]:
        return [e for rows in self.stations.values() for e in rows]

    def busy_entries(self) -> list[StationEntry]:
        """Busy entries, oldest issued first."""
        return sorted((e for e in self.entries() if e.busy), key=lambda e: e.seq)

    def by_tag(self, tag: str) -> StationEntry:
        return next(e for e in self.entries() if e.tag == tag)

    def row(self, entry: StationEntry) -> TimelineRow:
        return self.timeline[entry.seq]

    def new_row(self, instr: Instruction) -> TimelineRow:
        iteration = sum(1 for r in self.timeline if r.pc == instr.pc)
        row = TimelineRow(seq=len(self.timeline), pc=instr.pc, text=str(instr),
                          iteration=iteration, issue=self.cycle)
        self.timeline.append(row)
        return row

    def finished(self) -> bool:
        return self.pc >= len(self.program) and not any(e.busy for e in self.entries())
