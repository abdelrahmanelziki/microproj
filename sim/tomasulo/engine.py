"""Tomasulo engine: wires the parts together and builds Snapshots. SHARED, already implemented."""
from __future__ import annotations

from dataclasses import replace

from sim.config import SimConfig
from sim.isa import Instruction
from sim.memory.cache import DataCache
from sim.memory.memory import Memory
from sim.registers import RegisterFile
from sim.snapshot import Snapshot, StationView
from sim.tomasulo.backend import Backend
from sim.tomasulo.frontend import Frontend
from sim.tomasulo.state import TomasuloState

QUEUE_PREVIEW = 8


class TomasuloEngine:
    def __init__(self, program: list[Instruction], config: SimConfig, cache=None) -> None:
        memory = Memory(config.memory_size, config.initial_memory)
        if cache is None:
            cache = DataCache(memory, config.cache_size, config.block_size,
                              config.hit_latency, config.miss_penalty)
        regs = RegisterFile(config.initial_int_regs, config.initial_fp_regs)
        self.state = TomasuloState(program, config, memory, cache, regs)
        self.frontend = Frontend(self.state)
        self.backend = Backend(self.frontend.on_branch_resolved)

    def is_done(self) -> bool:
        return self.state.finished()

    def step(self) -> Snapshot:
        s = self.state
        if not self.is_done():
            s.cycle += 1
            s.cdb_this_cycle = []
            s.log = []
            s.busy_at_cycle_start = {e.tag for e in s.entries() if e.busy}
            s.mem_done_this_cycle = []
            self.backend.write_back(s)
            self.backend.execute(s)
            self.frontend.issue(s)
        return self.snapshot()

    def snapshot(self) -> Snapshot:
        s = self.state
        stations = {
            typ.value: [
                StationView(
                    tag=e.tag, busy=e.busy, op=e.instr.op.value if e.instr else "",
                    vj=e.vj, vk=e.vk, qj=e.qj, qk=e.qk, address=e.address,
                    remaining=e.remaining, instruction=str(e.instr) if e.instr else "",
                ) for e in rows
            ] for typ, rows in s.stations.items()
        }
        return Snapshot(
            cycle=s.cycle,
            done=self.is_done(),
            timeline=[replace(r) for r in s.timeline],
            stations=stations,
            int_regs=s.regs.snapshot("R"),
            fp_regs=s.regs.snapshot("F"),
            cache=s.cache.lines(),
            cache_hits=s.cache.hits,
            cache_misses=s.cache.misses,
            queue=[str(i) for i in s.program[s.pc:s.pc + QUEUE_PREVIEW]],
            cdb=list(s.cdb_this_cycle),
            predictor=s.predictor.snapshot() if s.predictor else {},
            log=list(s.log),
        )

