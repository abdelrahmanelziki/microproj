"""Stand-ins so each person can test without waiting for the others. SHARED.

    FakeCache       - fixed-latency cache over Memory (use until P2's DataCache is done)
    make_state      - a TomasuloState ready for P3/P4 unit tests
    ins(...)        - build an Instruction without the parser
"""
from __future__ import annotations

from sim.config import SimConfig
from sim.isa import Instruction, Op
from sim.memory.memory import Memory
from sim.registers import RegisterFile
from sim.snapshot import CacheLineView


class FakeCache:
    def __init__(self, memory: Memory, latency: int = 2) -> None:
        self.memory = memory
        self.latency = latency
        self.hits = 0
        self.misses = 0

    def access(self, addr: int, size: int, now: int) -> int:
        self.hits += 1
        return self.latency

    def read(self, addr: int, size: int) -> bytes:
        return self.memory.read(addr, size)

    def write(self, addr: int, data: bytes) -> None:
        self.memory.write(addr, data)

    def lines(self) -> list[CacheLineView]:
        return []


def ins(pc: int, op: Op, rd=None, rs=None, rt=None, imm=0, target=None, text="") -> Instruction:
    return Instruction(pc=pc, op=op, rd=rd, rs=rs, rt=rt, imm=imm, target=target,
                       text=text or f"{op.value} {rd or ''} {rs or ''} {rt or ''} {imm}")


def make_state(program: list[Instruction], config: SimConfig | None = None):
    from sim.tomasulo.state import TomasuloState
    config = config or SimConfig()
    memory = Memory(config.memory_size, config.initial_memory)
    regs = RegisterFile(config.initial_int_regs, config.initial_fp_regs)
    return TomasuloState(program, config, memory, FakeCache(memory), regs)
