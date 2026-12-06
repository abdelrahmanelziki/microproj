"""Regular (in-order, no out-of-order execution) pipeline engine.   OWNER: P5

The PDF asks the simulator to also run the code "if no out-of-order execution was
available". Same inputs (program + SimConfig), same output (Snapshot per cycle),
so the GUI shows both modes the same way.

Suggested model (decide and document):
  * stages IF, ID, EX, MEM, WB, one instruction per stage, in order
  * EX takes the user latency of the op; MEM takes cache.access(...) for loads/stores
  * RAW hazards stall in ID until the producer's value is available (with or without
    forwarding - your choice, say which); WAR/WAW cannot happen in order but say why
  * branches: resolve in EX (or ID), use the same 2-bit predictor idea or predict
    not-taken, and flush the wrongly fetched instructions
  * fill Snapshot.pipeline = {"IF": "...", "ID": "...", ...} and Snapshot.timeline
    (issue = ID cycle, exec_start/exec_end = EX, write = WB) so the GUI tables work

Reuse: sim.alu, sim.registers.RegisterFile, sim.memory (Memory + DataCache),
sim.isa.encode/decode. Tests can pass sim.testing.FakeCache until the real cache is done.
"""
from __future__ import annotations

from sim.config import SimConfig
from sim.isa import Instruction
from sim.memory.cache import DataCache
from sim.memory.memory import Memory
from sim.registers import RegisterFile
from sim.snapshot import Snapshot


class PipelineEngine:
    def __init__(self, program: list[Instruction], config: SimConfig, cache=None) -> None:
        self.program = program
        self.config = config
        self.memory = Memory(config.memory_size, config.initial_memory)
        self.cache = cache or DataCache(self.memory, config.cache_size, config.block_size,
                                        config.hit_latency, config.miss_penalty)
        self.regs = RegisterFile(config.initial_int_regs, config.initial_fp_regs)
        self.cycle = 0

    def is_done(self) -> bool:
        raise NotImplementedError("P5: pipeline engine")

    def step(self) -> Snapshot:
        raise NotImplementedError("P5: pipeline engine")

    def snapshot(self) -> Snapshot:
        raise NotImplementedError("P5: pipeline engine")
