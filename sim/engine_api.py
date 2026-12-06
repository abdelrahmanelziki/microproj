"""The one interface the GUI talks to. SHARED, already implemented."""
from __future__ import annotations

from typing import Protocol

from sim.config import SimConfig
from sim.isa import Instruction
from sim.snapshot import Snapshot

MODES = ("tomasulo", "pipeline")


class Engine(Protocol):
    def step(self) -> Snapshot: ...       # advance one cycle, return the new state
    def snapshot(self) -> Snapshot: ...   # current state without advancing
    def is_done(self) -> bool: ...


def create_engine(mode: str, program: list[Instruction], config: SimConfig) -> Engine:
    if mode == "tomasulo":
        from sim.tomasulo.engine import TomasuloEngine
        return TomasuloEngine(program, config)
    if mode == "pipeline":
        from sim.pipeline.engine import PipelineEngine
        return PipelineEngine(program, config)
    raise ValueError(f"mode must be one of {MODES}")


def run_to_end(engine: Engine, max_cycles: int = 10_000) -> list[Snapshot]:
    """All snapshots, cycle 0 first. The GUI keeps this list to step backwards too."""
    history = [engine.snapshot()]
    while not engine.is_done():
        if len(history) > max_cycles:
            raise RuntimeError(f"no finish after {max_cycles} cycles (deadlock?)")
        history.append(engine.step())
    return history
