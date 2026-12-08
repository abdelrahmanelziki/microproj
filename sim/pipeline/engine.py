"""Regular (in-order, no out-of-order execution) pipeline engine.   OWNER: P5

Same inputs as Tomasulo (program + SimConfig) and the same output (a Snapshot per cycle),
so the GUI shows both modes the same way and we can compare cycle counts.

------------------------------------------------------------------------------
DESIGN (copy into the P5 report section)
------------------------------------------------------------------------------
Five stages, in order, at most ONE instruction in each stage:

    IF   fetch                         1 cycle
    ID   decode + wait for operands    1 cycle, stays here while a RAW hazard stalls it
    EX   execute                       user latency of the op (FP_ADD, FP_MUL, ADDI, BRANCH...)
                                       loads/stores: 1 cycle to compute the address
    MEM  data cache                    loads/stores: cache.access() cycles (hit, or hit + miss
                                       penalty); every other instruction: 1 cycle, does nothing
    WB   write the register file       1 cycle

There is only one EX unit and it is not pipelined: a 10-cycle MUL.D blocks EX for 10 cycles,
and everything behind it waits (structural stall). That is the big difference with Tomasulo,
where independent instructions run in other stations meanwhile.

How a cycle works (stages handled from WB back to IF, so a stage freed this cycle can be
filled this cycle, like a real pipeline):
  * an instruction leaves its stage when it has spent all its cycles there AND the next
    stage is free; otherwise it stays (stall) and everything behind it stays too
  * ID -> EX also needs every source register to be ready (see forwarding)

Hazards:
  * RAW: stall in ID. WITH FORWARDING: a value can be used starting the cycle after it is
    produced: ALU results at the end of EX, load results at the end of MEM. So the
    consumer enters EX in the next cycle without waiting for WB.
  * WAR and WAW cannot happen: instructions read operands (entering EX) and write registers
    (WB) in program order, and only one instruction is in each stage.
  * Memory "address clashes" cannot happen either: only one instruction is in MEM at a time,
    in program order.

Branches:
  * predicted at IF with the same 2-bit predictor as Tomasulo (sim/tomasulo/predictor.py,
    starts at 11), so both modes are compared fairly. Predicted taken -> fetch the target next.
  * resolved at the END of EX. Wrong prediction: the instructions in IF and ID are on the
    wrong path; they are flushed (never reached EX, so they changed nothing) and fetching
    restarts from the correct pc in the next cycle.

Timeline columns in the GUI for this mode: issue = cycle it entered ID, exec start/end = EX
cycles, write = WB cycle. The note shows the MEM cycles and why it stalled.
"""
from __future__ import annotations

from dataclasses import dataclass, replace

from sim.alu import branch_taken, compute, effective_address
from sim.config import SimConfig
from sim.isa import BRANCHES, LATENCY_KEY, LOADS, STORES, Instruction, access_size, decode, encode
from sim.memory.cache import DataCache
from sim.memory.memory import Memory
from sim.registers import RegisterFile
from sim.snapshot import Snapshot, TimelineRow
from sim.tomasulo.predictor import TwoBitPredictor

STAGES = ("IF", "ID", "EX", "MEM", "WB")
QUEUE_PREVIEW = 8


@dataclass
class _InFlight:
    """One instruction moving down the pipeline."""
    instr: Instruction
    row: TimelineRow
    remaining: int = 0               # cycles still to spend in the current stage
    predicted_taken: bool = False    # branches: what IF guessed
    vj: int | float | None = None    # operand values, read when entering EX
    vk: int | float | None = None
    address: int | None = None       # loads/stores, computed in EX
    result: int | float | None = None
    result_cycle: int | None = None  # cycle the result was produced (for forwarding)

    @property
    def done_here(self) -> bool:
        return self.remaining <= 0

    @property
    def writes_register(self) -> bool:
        return self.instr.rd is not None and self.instr.op not in STORES | BRANCHES


class PipelineEngine:
    def __init__(self, program: list[Instruction], config: SimConfig, cache=None) -> None:
        self.program = program
        self.config = config
        self.memory = Memory(config.memory_size, config.initial_memory)
        self.cache = cache or DataCache(self.memory, config.cache_size, config.block_size,
                                        config.hit_latency, config.miss_penalty)
        self.regs = RegisterFile(config.initial_int_regs, config.initial_fp_regs)
        self.predictor = TwoBitPredictor()
        self.cycle = 0
        self.pc = 0                                  # next instruction to fetch
        self.stages: dict[str, _InFlight | None] = {s: None for s in STAGES}
        self.timeline: list[TimelineRow] = []
        self.log: list[str] = []

    # ------------------------------------------------------------------ public
    def is_done(self) -> bool:
        # an instruction that finished WB is still shown in WB this cycle, but it is done
        wb = self.stages["WB"]
        return (self.pc >= len(self.program) and (wb is None or wb.done_here)
                and all(self.stages[s] is None for s in ("IF", "ID", "EX", "MEM")))

    def step(self) -> Snapshot:
        if not self.is_done():
            self.cycle += 1
            self.log = []
            self._advance()
            self._work()
        return self.snapshot()

    def snapshot(self) -> Snapshot:
        return Snapshot(
            cycle=self.cycle,
            done=self.is_done(),
            timeline=[replace(r) for r in self.timeline],
            int_regs=self.regs.snapshot("R"),
            fp_regs=self.regs.snapshot("F"),
            cache=self.cache.lines(),
            cache_hits=self.cache.hits,
            cache_misses=self.cache.misses,
            queue=[str(i) for i in self.program[self.pc:self.pc + QUEUE_PREVIEW]],
            predictor=self.predictor.snapshot(),
            pipeline={s: (str(f.instr) if f else "") for s, f in self.stages.items()},
            log=list(self.log),
        )

    # ------------------------------------------------- 1. move between stages
    def _advance(self) -> None:
        """Move instructions forward, back to front. Each move starts the new stage's cycles."""
        st = self.stages

        wb = st["WB"]
        if wb and wb.done_here:                       # finished WB last cycle: retire
            st["WB"] = None

        mem = st["MEM"]
        if mem and mem.done_here and st["WB"] is None:
            st["MEM"], st["WB"] = None, mem
            mem.remaining = 1

        ex = st["EX"]
        if ex and ex.done_here and st["MEM"] is None:
            st["EX"], st["MEM"] = None, ex
            if ex.instr.op in LOADS | STORES:
                ex.remaining = self.cache.access(ex.address, access_size(ex.instr.op), self.cycle)
                ex.row.note = f"MEM {self.cycle}-{self.cycle + ex.remaining - 1}"
            else:
                ex.remaining = 1

        idd = st["ID"]
        if idd and idd.done_here:
            if st["EX"] is not None:
                idd.row.note = f"stall: EX busy with {st['EX'].instr}"
            else:
                waiting_on = self._raw_hazard(idd)
                if waiting_on:
                    idd.row.note = f"RAW stall: waiting for {waiting_on}"
                else:
                    self._read_operands(idd)
                    st["ID"], st["EX"] = None, idd
                    idd.remaining = self._ex_latency(idd.instr)
                    idd.row.exec_start = self.cycle
                    idd.row.note = ""

        iff = st["IF"]
        if iff and iff.done_here and st["ID"] is None:
            st["IF"], st["ID"] = None, iff
            iff.remaining = 1
            iff.row.issue = self.cycle

        if st["IF"] is None and self.pc < len(self.program):
            self._fetch()

    def _fetch(self) -> None:
        instr = self.program[self.pc]
        row = TimelineRow(seq=len(self.timeline), pc=instr.pc, text=str(instr),
                          iteration=sum(1 for r in self.timeline if r.pc == instr.pc))
        self.timeline.append(row)
        f = _InFlight(instr, row, remaining=1)
        self.stages["IF"] = f
        if instr.op in BRANCHES:
            f.predicted_taken = self.predictor.predict(instr.pc)
            self.pc = instr.target if f.predicted_taken else instr.pc + 1
            self.log.append(f"IF {instr}: predicted {'taken' if f.predicted_taken else 'not taken'}")
        else:
            self.pc += 1

    # -------------------------------------------------- 2. work in each stage
    def _work(self) -> None:
        """Every instruction spends one cycle in its stage; finish the stage's job on the last one."""
        for stage in ("WB", "MEM", "EX", "ID", "IF"):
            f = self.stages[stage]
            if f is None or f.done_here:
                continue                              # empty, or stalled after finishing
            f.remaining -= 1
            if f.done_here:
                getattr(self, f"_finish_{stage.lower()}", lambda _f: None)(f)

    def _finish_ex(self, f: _InFlight) -> None:
        op = f.instr.op
        f.row.exec_end = self.cycle
        if op in LOADS | STORES:
            f.address = effective_address(int(f.vj), f.instr.imm)
        elif op in BRANCHES:
            self._resolve_branch(f, branch_taken(op, int(f.vj), int(f.vk)))
        else:
            f.result = compute(op, f.vj, f.vk, f.instr.imm)
            f.result_cycle = self.cycle               # forwardable from the next cycle

    def _finish_mem(self, f: _InFlight) -> None:
        op = f.instr.op
        if op in LOADS:
            f.result = decode(op, self.cache.read(f.address, access_size(op)))
            f.result_cycle = self.cycle
        elif op in STORES:
            self.cache.write(f.address, encode(op, f.vk))
            self.log.append(f"{f.instr}: stored to address {f.address}")

    def _finish_wb(self, f: _InFlight) -> None:
        f.row.write = self.cycle
        if f.writes_register:
            self.regs.set(f.instr.rd, f.result)

    # ------------------------------------------------------------ branches
    def _resolve_branch(self, f: _InFlight, taken: bool) -> None:
        self.predictor.update(f.instr.pc, taken)
        bits = self.predictor.snapshot()[f.instr.pc]
        outcome = "taken" if taken else "not taken"
        if taken == f.predicted_taken:
            f.row.note = f"{outcome}, predicted correctly; bits now {bits}"
            return
        flushed = 0
        for stage in ("IF", "ID"):                    # younger instructions = wrong path
            victim = self.stages[stage]
            if victim is not None:
                victim.row.flushed = True
                victim.row.note = f"flushed ({f.instr} mispredicted)"
                self.stages[stage] = None
                flushed += 1
        self.pc = f.instr.target if taken else f.instr.pc + 1
        f.row.note = f"{outcome}, MISPREDICTED, flushed {flushed}; bits now {bits}"
        self.log.append(f"{f.instr}: misprediction, flushed {flushed}, next pc {self.pc}")

    # ------------------------------------------------- RAW hazards / forwarding
    def _producer(self, reg: str) -> _InFlight | None:
        """Youngest instruction AHEAD of ID that will write `reg` (EX is the youngest)."""
        if reg.upper() == "R0":
            return None
        for stage in ("EX", "MEM", "WB"):
            f = self.stages[stage]
            if f is not None and f.writes_register and f.instr.rd == reg.upper():
                return f
        return None

    def _raw_hazard(self, f: _InFlight) -> str | None:
        """Name of the register we must wait for, or None if all sources can be read now."""
        for reg in f.instr.sources:
            p = self._producer(reg)
            if p is not None and (p.result_cycle is None or p.result_cycle >= self.cycle):
                return f"{reg} from {p.instr}"
        return None

    def _value(self, reg: str | None):
        if reg is None:
            return None
        p = self._producer(reg)
        return p.result if p is not None else self.regs.get(reg)   # forwarded, or register file

    def _read_operands(self, f: _InFlight) -> None:
        f.vj = self._value(f.instr.rs)
        f.vk = self._value(f.instr.rt)

    def _ex_latency(self, instr: Instruction) -> int:
        if instr.op in LOADS | STORES:
            return 1                                  # address calculation
        return max(1, self.config.latency_of(LATENCY_KEY[instr.op]))
