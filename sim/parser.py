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

import re
from dataclasses import replace
from pathlib import Path

from sim.isa import BRANCHES, LOADS, STORES, Instruction, Op


class ParseError(ValueError):
    def __init__(self, line_no: int, line: str, message: str) -> None:
        super().__init__(f"line {line_no}: {message}: {line.strip()!r}")
        self.line_no = line_no


_LABEL = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
_REGISTER = re.compile(r"^([RF])(\d+)$", re.IGNORECASE)
_MEMORY = re.compile(r"^([+-]?\d+)?\((R\d+)\)$", re.IGNORECASE)
_OPS = {op.value: op for op in Op}


def _register(token: str, line_no: int, line: str, prefix: str | None = None) -> str:
    match = _REGISTER.fullmatch(token.strip())
    if match is None:
        raise ParseError(line_no, line, f"invalid register {token!r}")
    reg_prefix, number = match.groups()
    reg_prefix = reg_prefix.upper()
    if int(number) > 31:
        raise ParseError(line_no, line, f"register {token!r} is outside R0-R31/F0-F31")
    if prefix is not None and reg_prefix != prefix:
        raise ParseError(line_no, line, f"expected a {prefix} register, got {token!r}")
    return f"{reg_prefix}{int(number)}"


def _immediate(token: str, line_no: int, line: str) -> int:
    value = token.strip()
    if value.startswith("#"):
        value = value[1:]
    if not re.fullmatch(r"[+-]?\d+", value):
        raise ParseError(line_no, line, f"invalid immediate {token!r}")
    return int(value, 10)


def _memory_operand(token: str, line_no: int, line: str) -> tuple[int, str]:
    match = _MEMORY.fullmatch(token.strip())
    if match is None:
        raise ParseError(line_no, line, f"invalid memory operand {token!r}")
    offset, base = match.groups()
    return (int(offset or "0", 10), _register(base, line_no, line, "R"))


def parse_program(source: str) -> list[Instruction]:
    """Parse the whole program text. pcs are 0, 1, 2, ... in order."""
    instructions: list[Instruction] = []
    labels: dict[str, int] = {}
    pending: list[str] = []
    unresolved: list[tuple[int, str, str, int]] = []

    for line_no, raw_line in enumerate(source.splitlines(), start=1):
        line = raw_line.split(";", 1)[0].split("//", 1)[0].strip()
        if not line or line.startswith("#"):
            continue

        label = None
        if ":" in line:
            label, line = line.split(":", 1)
            label = label.strip()
            if not _LABEL.fullmatch(label):
                raise ParseError(line_no, raw_line, f"invalid label {label!r}")
            key = label.upper()
            if key in labels:
                raise ParseError(line_no, raw_line, f"duplicate label {label!r}")
            labels[key] = len(instructions)
            line = line.strip()
            if not line:
                pending.append(label)
                continue

        tokens = line.split(None, 1)
        op_name = tokens[0].upper()
        op = _OPS.get(op_name)
        if op is None:
            raise ParseError(line_no, raw_line, f"unknown opcode {tokens[0]!r}")
        operands = [part.strip() for part in tokens[1].split(",")] if len(tokens) == 2 else []
        if any(not operand for operand in operands):
            raise ParseError(line_no, raw_line, "empty operand")

        source_text = raw_line.strip()
        instruction_label = label or (pending[0] if pending else None)
        pending.clear()
        instruction = Instruction(
            pc=len(instructions), op=op, label=instruction_label, text=source_text
        )

        if op in (Op.ADD_D, Op.SUB_D, Op.MUL_D, Op.DIV_D,
                  Op.ADD_S, Op.SUB_S, Op.MUL_S, Op.DIV_S):
            if len(operands) != 3:
                raise ParseError(line_no, raw_line, f"{op.value} expects 3 operands")
            instruction = replace(
                instruction,
                rd=_register(operands[0], line_no, raw_line, "F"),
                rs=_register(operands[1], line_no, raw_line, "F"),
                rt=_register(operands[2], line_no, raw_line, "F"),
            )
        elif op in (Op.ADDI, Op.SUBI):
            if len(operands) != 3:
                raise ParseError(line_no, raw_line, f"{op.value} expects 3 operands")
            instruction = replace(
                instruction,
                rd=_register(operands[0], line_no, raw_line, "R"),
                rs=_register(operands[1], line_no, raw_line, "R"),
                imm=_immediate(operands[2], line_no, raw_line),
            )
        elif op in BRANCHES:
            if len(operands) != 3:
                raise ParseError(line_no, raw_line, f"{op.value} expects 3 operands")
            target = operands[2]
            instruction = replace(
                instruction,
                rs=_register(operands[0], line_no, raw_line, "R"),
                rt=_register(operands[1], line_no, raw_line, "R"),
            )
            unresolved.append((len(instructions), target, raw_line, line_no))
        elif op in LOADS:
            if len(operands) != 2:
                raise ParseError(line_no, raw_line, f"{op.value} expects 2 operands")
            offset, base = _memory_operand(operands[1], line_no, raw_line)
            dest_prefix = "R" if op in (Op.LW, Op.LD) else "F"
            instruction = replace(
                instruction,
                rd=_register(operands[0], line_no, raw_line, dest_prefix),
                rs=base,
                imm=offset,
            )
        elif op in STORES:
            if len(operands) != 2:
                raise ParseError(line_no, raw_line, f"{op.value} expects 2 operands")
            offset, base = _memory_operand(operands[1], line_no, raw_line)
            value_prefix = "R" if op in (Op.SW, Op.SD) else "F"
            instruction = replace(
                instruction,
                rt=_register(operands[0], line_no, raw_line, value_prefix),
                rs=base,
                imm=offset,
            )

        instructions.append(instruction)

    for pc, target, raw_line, line_no in unresolved:
        target_pc = labels.get(target.upper())
        if target_pc is None:
            raise ParseError(line_no, raw_line, f"undefined branch target {target!r}")
        instructions[pc] = replace(instructions[pc], target=target_pc)

    return instructions


def parse_file(path: str | Path) -> list[Instruction]:
    return parse_program(Path(path).read_text(encoding="utf-8"))
