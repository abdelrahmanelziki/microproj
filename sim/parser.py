"""Assembly text -> list[Instruction].            OWNER: P1

Input format (Lectures 1-3), case-insensitive:

    ADDI R1, R0, #0
    LOOP:                 <- label alone on a line labels the NEXT instruction
    L.D F0, 0(R1)
    MUL.D F2, F0, F4
    S.D F2, 0(R1)
    BNE R1, R2, LOOP
    END: ADD.D F0, F0, F0 <- label on the same line also allowed

Rules to support:
  * blank lines and comments (';' or '//' or '#' at the start of a line) are ignored
  * immediates written as '#8', '8' or '-8'
  * memory operands 'offset(Rbase)', offset may be omitted: '(R1)' == '0(R1)'
  * branch targets are labels; resolve them to pc indices
  * registers R0-R31 and F0-F31 only; give a clear ParseError with the line number otherwise
  * see sim/isa.py Instruction docstring for which field gets which operand
"""
from __future__ import annotations

from pathlib import Path

from sim.isa import Instruction


class ParseError(ValueError):
    def __init__(self, line_no: int, line: str, message: str) -> None:
        super().__init__(f"line {line_no}: {message}: {line.strip()!r}")
        self.line_no = line_no


def parse_program(source: str) -> list[Instruction]:
    """Parse the whole program text. pcs are 0, 1, 2, ... in order."""
    raise NotImplementedError("P1: parser")


def parse_file(path: str | Path) -> list[Instruction]:
    return parse_program(Path(path).read_text(encoding="utf-8"))
