"""What each instruction computes. SHARED, already implemented.

Used by the Tomasulo back end, the pipeline engine and the reference interpreter,
so all three agree on results.
"""
from __future__ import annotations

from sim.isa import Op


def compute(op: Op, a: int | float, b: int | float | None = None, imm: int = 0) -> int | float:
    """Result of an ALU op. `a`, `b` are source values; `imm` the immediate."""
    if op in (Op.ADD_D, Op.ADD_S):
        return a + b
    if op in (Op.SUB_D, Op.SUB_S):
        return a - b
    if op in (Op.MUL_D, Op.MUL_S):
        return a * b
    if op in (Op.DIV_D, Op.DIV_S):
        return a / b if b != 0 else float("inf")
    if op == Op.ADDI:
        return int(a) + imm
    if op == Op.SUBI:
        return int(a) - imm
    raise ValueError(f"{op} is not an ALU op")


def branch_taken(op: Op, a: int, b: int) -> bool:
    if op == Op.BNE:
        return a != b
    if op == Op.BEQ:
        return a == b
    raise ValueError(f"{op} is not a branch")


def effective_address(base: int, offset: int) -> int:
    return int(base) + offset
