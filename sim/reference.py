"""Sequential reference interpreter.                OWNER: P1

Runs the program one instruction at a time with no timing at all, to get the
CORRECT final register and memory state. Integration tests compare the
Tomasulo engine and the pipeline engine against this, so hazards bugs
(RAW/WAR/WAW, address clashes, wrong flushes) show up as wrong final values.

Use sim.alu for every result and sim.isa.encode/decode + Memory for loads/stores
(no cache needed here).
"""
from __future__ import annotations

from dataclasses import dataclass

from sim.config import SimConfig
from sim.isa import Instruction
from sim.memory.memory import Memory
from sim.registers import RegisterFile


@dataclass
class ReferenceResult:
    registers: RegisterFile
    memory: Memory
    executed: int          # number of dynamic instructions executed


def run_reference(program: list[Instruction], config: SimConfig,
                  max_steps: int = 100_000) -> ReferenceResult:
    """Execute until pc runs past the last instruction. Raise if max_steps is hit (infinite loop)."""
    raise NotImplementedError("P1: reference interpreter")
