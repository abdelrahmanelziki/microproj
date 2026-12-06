"""Instruction set: opcodes, the Instruction record and value encodings.

SHARED CONTRACT - owned by the whole team. Change it only after telling everyone.
"""
from __future__ import annotations

import struct
from dataclasses import dataclass
from enum import Enum


class StationType(str, Enum):
    """Which reservation station / buffer an instruction goes to."""
    FP_ADD = "FP_ADD"   # ADD.D, SUB.D, ADD.S, SUB.S
    FP_MUL = "FP_MUL"   # MUL.D, DIV.D, MUL.S, DIV.S
    INT = "INT"         # ADDI, SUBI, BNE, BEQ
    LOAD = "LOAD"       # LW, LD, L.S, L.D
    STORE = "STORE"     # SW, SD, S.S, S.D


class Op(str, Enum):
    ADD_D = "ADD.D"
    SUB_D = "SUB.D"
    MUL_D = "MUL.D"
    DIV_D = "DIV.D"
    ADD_S = "ADD.S"
    SUB_S = "SUB.S"
    MUL_S = "MUL.S"
    DIV_S = "DIV.S"
    ADDI = "ADDI"
    SUBI = "SUBI"
    BNE = "BNE"
    BEQ = "BEQ"
    LW = "LW"
    LD = "LD"
    L_S = "L.S"
    L_D = "L.D"
    SW = "SW"
    SD = "SD"
    S_S = "S.S"
    S_D = "S.D"


STATION_OF: dict[Op, StationType] = {
    Op.ADD_D: StationType.FP_ADD, Op.SUB_D: StationType.FP_ADD,
    Op.ADD_S: StationType.FP_ADD, Op.SUB_S: StationType.FP_ADD,
    Op.MUL_D: StationType.FP_MUL, Op.DIV_D: StationType.FP_MUL,
    Op.MUL_S: StationType.FP_MUL, Op.DIV_S: StationType.FP_MUL,
    Op.ADDI: StationType.INT, Op.SUBI: StationType.INT,
    Op.BNE: StationType.INT, Op.BEQ: StationType.INT,
    Op.LW: StationType.LOAD, Op.LD: StationType.LOAD,
    Op.L_S: StationType.LOAD, Op.L_D: StationType.LOAD,
    Op.SW: StationType.STORE, Op.SD: StationType.STORE,
    Op.S_S: StationType.STORE, Op.S_D: StationType.STORE,
}

# Key used to look up the user-entered latency in SimConfig.latencies.
# Loads/stores have no entry: their time comes from the cache (hit latency / miss penalty).
LATENCY_KEY: dict[Op, str] = {
    Op.ADD_D: "FP_ADD", Op.ADD_S: "FP_ADD",
    Op.SUB_D: "FP_SUB", Op.SUB_S: "FP_SUB",
    Op.MUL_D: "FP_MUL", Op.MUL_S: "FP_MUL",
    Op.DIV_D: "FP_DIV", Op.DIV_S: "FP_DIV",
    Op.ADDI: "ADDI", Op.SUBI: "SUBI",
    Op.BNE: "BRANCH", Op.BEQ: "BRANCH",
}

BRANCHES = {Op.BNE, Op.BEQ}
LOADS = {Op.LW, Op.LD, Op.L_S, Op.L_D}
STORES = {Op.SW, Op.SD, Op.S_S, Op.S_D}

# Bytes moved by each memory op, and its struct format (little-endian).
_MEM_FORMAT: dict[Op, str] = {
    Op.LW: "<i", Op.SW: "<i",   # 32-bit int
    Op.LD: "<q", Op.SD: "<q",   # 64-bit int
    Op.L_S: "<f", Op.S_S: "<f",  # 32-bit float
    Op.L_D: "<d", Op.S_D: "<d",  # 64-bit float
}


def access_size(op: Op) -> int:
    """Number of bytes a load/store reads or writes."""
    return struct.calcsize(_MEM_FORMAT[op])


def encode(op: Op, value: int | float) -> bytes:
    """Value in a register -> bytes to write to memory for store `op`."""
    fmt = _MEM_FORMAT[op]
    if fmt in ("<i", "<q"):
        value = int(value)
    return struct.pack(fmt, value)


def decode(op: Op, data: bytes) -> int | float:
    """Bytes read from memory -> value to put in the register for load `op`."""
    return struct.unpack(_MEM_FORMAT[op], data)[0]


@dataclass(frozen=True)
class Instruction:
    """One parsed line of the program. Fields per form:

    ALU FP     ADD.D F2, F0, F4      rd=F2  rs=F0  rt=F4
    ALU INT    ADDI R1, R1, #8       rd=R1  rs=R1  imm=8
    Load       L.D F0, 8(R1)         rd=F0  rs=R1 (base)  imm=8 (offset)
    Store      S.D F2, 8(R1)         rt=F2 (value)  rs=R1 (base)  imm=8
    Branch     BNE R1, R2, LOOP      rs=R1  rt=R2  target=<pc of LOOP>
    """
    pc: int                       # index in the program (0, 1, 2, ...)
    op: Op
    rd: str | None = None         # destination register name, e.g. "F2" / "R1"
    rs: str | None = None         # first source (base register for loads/stores)
    rt: str | None = None         # second source (value register for stores)
    imm: int = 0                  # immediate / memory offset
    target: int | None = None     # branch target pc (labels already resolved)
    label: str | None = None      # label defined on this line, if any
    text: str = ""                # original source text, for display

    @property
    def station_type(self) -> StationType:
        return STATION_OF[self.op]

    @property
    def sources(self) -> list[str]:
        return [r for r in (self.rs, self.rt) if r is not None]

    def __str__(self) -> str:
        return self.text or self.op.value
