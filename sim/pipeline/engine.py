"""Regular in-order pipeline (no out-of-order).   OWNER: P5
IF -> ID -> EX -> MEM -> WB. One instruction per stage, except EX: the execution units are
pipelined, so EX holds several (one enters per cycle, they leave in order).  Notes: docs/p5_pipeline.md
"""
from dataclasses import dataclass, replace

from sim.alu import branch_taken, compute
from sim.isa import BRANCHES, LATENCY_KEY, LOADS, STORES, access_size, decode, encode
from sim.memory.cache import DataCache
from sim.memory.memory import Memory
from sim.registers import RegisterFile
from sim.snapshot import Snapshot, TimelineRow
from sim.tomasulo.predictor import TwoBitPredictor

MEM_OPS = LOADS | STORES


@dataclass
class Slot:                       # one instruction inside the pipeline
    instr: object
    row: TimelineRow
    left: int = 1                 # cycles left in its current stage
    guess: bool = False           # branches: predicted taken?
    a: object = None              # value of rs
    b: object = None              # value of rt
    addr: int = 0
    result: object = None
    ready_at: int = None          # cycle the result was made (can forward after it)


def writes(s):                    # does it write a register?
    return s.instr.rd not in (None, "R0")


class PipelineEngine:
    def __init__(self, program, config, cache=None):
        self.program, self.config = program, config
        self.memory = Memory(config.memory_size, config.initial_memory)
        self.cache = cache or DataCache(self.memory, config.cache_size, config.block_size,
                                        config.hit_latency, config.miss_penalty)
        self.regs = RegisterFile(config.initial_int_regs, config.initial_fp_regs)
        self.predictor = TwoBitPredictor()
        self.cycle = self.pc = 0
        self.st = {"IF": None, "ID": None, "MEM": None, "WB": None}
        self.ex = []                  # instructions in EX, oldest first
        self.timeline = []

    def is_done(self):
        wb = self.st["WB"]
        return (self.pc >= len(self.program) and (wb is None or wb.left == 0)
                and not (self.st["IF"] or self.st["ID"] or self.ex or self.st["MEM"]))

    def step(self):
        if not self.is_done():
            self.cycle += 1
            self.move()
            self.work()
        return self.snapshot()

    # ---- 1. move instructions forward (back to front) ----
    def move(self):
        st = self.st
        if st["WB"] and st["WB"].left == 0:
            st["WB"] = None                                   # retire
        if self.can_go("MEM", "WB"):
            self.go("MEM", "WB", 1)
        if self.ex and self.ex[0].left == 0 and st["MEM"] is None:   # oldest in EX leaves first
            s = st["MEM"] = self.ex.pop(0)
            s.left = self.cache.access(s.addr, access_size(s.instr.op), self.cycle)                 if s.instr.op in MEM_OPS else 1
        if st["ID"] and st["ID"].left == 0 and not self.raw_stall(st["ID"]):
            s, st["ID"] = st["ID"], None
            s.a, s.b = self.read(s.instr.rs), self.read(s.instr.rt)
            s.row.exec_start = self.cycle
            s.left = self.ex_latency(s.instr.op)
            self.ex.append(s)                                   # pipelined: EX never "busy"
        if self.can_go("IF", "ID"):
            st["IF"].row.issue = self.cycle
            self.go("IF", "ID", 1)
        if st["IF"] is None and self.pc < len(self.program):
            self.fetch()

    def can_go(self, a, b):           # finished in stage a, and stage b is empty
        return self.st[a] is not None and self.st[a].left == 0 and self.st[b] is None

    def go(self, a, b, cycles):
        self.st[b], self.st[a] = self.st[a], None
        self.st[b].left = cycles

    def fetch(self):
        instr = self.program[self.pc]
        row = TimelineRow(len(self.timeline), instr.pc, str(instr),
                          iteration=sum(r.pc == instr.pc for r in self.timeline))
        self.timeline.append(row)
        s = self.st["IF"] = Slot(instr, row)
        self.pc += 1
        if instr.op in BRANCHES:
            s.guess = self.predictor.predict(instr.pc)
            if s.guess:
                self.pc = instr.target

    def ex_latency(self, op):
        if op in MEM_OPS:
            return 1                                          # address calculation
        return max(1, self.config.latencies[LATENCY_KEY[op]])

    # ---- 2. every instruction spends one cycle in its stage ----
    def work(self):
        slots = [("WB", self.st["WB"]), ("MEM", self.st["MEM"])] + [("EX", s) for s in self.ex]             + [("ID", self.st["ID"]), ("IF", self.st["IF"])]
        for name, s in slots:
            if s is None or s.left == 0 or s.row.flushed:     # empty, stalled, or just flushed
                continue
            s.left -= 1
            if s.left == 0:
                self.finish(name, s)

    def finish(self, stage, s):
        op = s.instr.op
        if stage == "EX":
            s.row.exec_end = self.cycle
            if op in MEM_OPS:
                s.addr = int(s.a) + s.instr.imm
            elif op in BRANCHES:
                self.resolve(s, branch_taken(op, s.a, s.b))
            else:
                s.result, s.ready_at = compute(op, s.a, s.b, s.instr.imm), self.cycle
        elif stage == "MEM" and op in LOADS:
            s.result, s.ready_at = decode(op, self.cache.read(s.addr, access_size(op))), self.cycle
        elif stage == "MEM" and op in STORES:
            self.cache.write(s.addr, encode(op, s.b))
        elif stage == "WB":
            s.row.write = self.cycle
            if writes(s):
                self.regs.set(s.instr.rd, s.result)

    def resolve(self, s, taken):      # branch finished EX
        self.predictor.update(s.instr.pc, taken)
        if taken == s.guess:
            return
        wrong = self.ex[self.ex.index(s) + 1:] + [self.st["ID"], self.st["IF"]]
        for w in wrong:                                       # wrong path: throw away
            if w:
                w.row.flushed = True
        del self.ex[self.ex.index(s) + 1:]
        self.st["ID"] = self.st["IF"] = None
        self.pc = s.instr.target if taken else s.instr.pc + 1

    # ---- RAW hazards + forwarding ----
    def producer(self, reg):          # youngest instruction ahead of ID that writes reg
        for s in self.ex[::-1] + [self.st["MEM"], self.st["WB"]]:
            if s and writes(s) and s.instr.rd == reg:
                return s
        return None

    def raw_stall(self, s):
        for reg in s.instr.sources:
            p = self.producer(reg)
            if p and (p.ready_at is None or p.ready_at >= self.cycle):
                return True                                   # value not made yet
        return False

    def read(self, reg):              # forwarded value, or from the register file
        if reg is None:
            return None
        p = self.producer(reg)
        return p.result if p else self.regs.get(reg)

    def snapshot(self):
        return Snapshot(
            cycle=self.cycle, done=self.is_done(),
            timeline=[replace(r) for r in self.timeline],
            int_regs=self.regs.snapshot("R"), fp_regs=self.regs.snapshot("F"),
            cache=self.cache.lines(), cache_hits=self.cache.hits, cache_misses=self.cache.misses,
            queue=[str(i) for i in self.program[self.pc:self.pc + 8]],
            predictor=self.predictor.snapshot(),
            pipeline={"IF": str(self.st["IF"].instr) if self.st["IF"] else "",
                      "ID": str(self.st["ID"].instr) if self.st["ID"] else "",
                      "EX": " | ".join(str(s.instr) for s in self.ex),
                      "MEM": str(self.st["MEM"].instr) if self.st["MEM"] else "",
                      "WB": str(self.st["WB"].instr) if self.st["WB"] else ""},
        )
