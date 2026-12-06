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

from sim.alu import branch_taken, compute, effective_address
from sim.config import SimConfig
from sim.isa import BRANCHES, LOADS, STORES, Instruction, Op, access_size, decode, encode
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
    registers = RegisterFile(config.initial_int_regs, config.initial_fp_regs)
    memory = Memory(config.memory_size, config.initial_memory)
    pc = 0
    executed = 0

    while 0 <= pc < len(program):
        if executed >= max_steps:
            raise RuntimeError(f"reference execution exceeded max_steps={max_steps}")
        instruction = program[pc]
        next_pc = pc + 1
        op = instruction.op

        if op in (Op.ADD_D, Op.SUB_D, Op.MUL_D, Op.DIV_D,
                  Op.ADD_S, Op.SUB_S, Op.MUL_S, Op.DIV_S):
            result = compute(op, registers.get(instruction.rs), registers.get(instruction.rt))
            registers.set(instruction.rd, result)
        elif op in (Op.ADDI, Op.SUBI):
            result = compute(op, registers.get(instruction.rs), imm=instruction.imm)
            registers.set(instruction.rd, result)
        elif op in BRANCHES:
            if branch_taken(op, registers.get(instruction.rs), registers.get(instruction.rt)):
                if instruction.target is None:
                    raise ValueError(f"branch at pc {pc} has no resolved target")
                next_pc = instruction.target
        elif op in LOADS:
            address = effective_address(registers.get(instruction.rs), instruction.imm)
            value = decode(op, memory.read(address, access_size(op)))
            registers.set(instruction.rd, value)
        elif op in STORES:
            address = effective_address(registers.get(instruction.rs), instruction.imm)
            memory.write(address, encode(op, registers.get(instruction.rt)))
        else:
            raise ValueError(f"unsupported instruction {op.value!r} at pc {pc}")

        executed += 1
        pc = next_pc

    return ReferenceResult(registers, memory, executed)
