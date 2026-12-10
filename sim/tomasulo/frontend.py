"""Tomasulo front end: issue, register renaming, branch prediction and flush.   OWNER: P3

Read sim/tomasulo/state.py first (cycle rules).

issue(state), called once per cycle, AFTER write_back and execute:
  * issue up to config.issue_width instructions, in program order, starting at state.pc
  * take program[state.pc]; stop if past the end
  * find a free entry of instr.station_type (state.free_entry); none free -> structural
    stall: nothing more issues this cycle (in-order issue), the same pc is tried next cycle
  * read the SOURCES first: for each source register use its producer tag (qj/qk) if it has
    one, else copy its value (vj/vk). rs -> j, rt -> k for every kind of instruction:
        ALU FP   rs, rt       ADDI/SUBI  rs (imm stays in instr)
        load     rs = base    store      rs = base, rt = value to store
        branch   rs, rt       loads/stores: address = instr.imm (P4 adds the base later)
  * THEN rename the destination (not for stores/branches): rd's producer = this entry's tag.
    Sources before destination matters for "ADDI R1, R1, #8": it must read the OLD R1.
  * timeline row + seq + issue_cycle
  * branches: ask the predictor; next pc = target if predicted taken, else pc + 1

RAW / WAR / WAW (all handled by renaming, no stalls needed):
  * RAW: a reader gets the producer's tag in qj/qk and waits for it on the CDB.
  * WAR: a reader copies the value (or tag) at issue, so a later writer of that register
    can't change what the reader already has.
  * WAW: the register's Qi always names the LATEST writer; the back end only writes a
    register whose Qi equals the broadcasting tag, so an older writer can't overwrite it.

Branches: our approach (no speculation, flush on misprediction)
  * After a branch issues, we keep issuing from the PREDICTED path, but every instruction
    after an unresolved branch gets entry.blocked_by_branch = that branch's tag, so the back
    end never starts it. Wrong-path instructions sit in stations and never execute, write
    memory or broadcast.
  * Renames made by those instructions are HELD in a side table (self.pending: one layer of
    renames per unresolved branch), not written into the register file. Later issues look in
    the newest layer first, so dependences on the predicted path still work.
    Why not rename the register file directly and repair Qi on a flush? Because then a value
    can be lost: in "LOOP: ADDI R1,R1,#1 / BNE R1,R2,LOOP", the wrong-path ADDI would set
    Qi(R1) to its own tag. When the real ADDI then broadcasts, the back end skips R1 (Qi
    doesn't match), and after the flush R1 would keep its stale old value. Holding the
    renames aside means the register file never sees a wrong-path tag.
  * on_branch_resolved(state, entry, taken), called by the back end at the branch's
    write-back:
      - update the predictor with the ACTUAL outcome
      - prediction correct: copy the branch's held renames into the register file, and
        unblock the instructions waiting for it (they may start executing next cycle)
      - prediction wrong: flush every entry issued after the branch (seq > branch seq):
        clear the station, mark its timeline row flushed. Throw away the held renames
        (nothing to repair in the register file). Set state.pc to the correct next pc, so
        issue (which runs later in this same cycle) fetches from the right path.
"""
from __future__ import annotations

from sim.isa import BRANCHES, LOADS, STORES, Instruction, access_size
from sim.tomasulo.predictor import STRONGLY_TAKEN, TwoBitPredictor
from sim.tomasulo.state import StationEntry, TomasuloState


class Frontend:
    def __init__(self, state: TomasuloState) -> None:
        self.predictor = TwoBitPredictor(initial_state=STRONGLY_TAKEN)  # bits start at 11
        state.predictor = self.predictor
        # branch seq -> what we predicted when it issued (True = taken)
        self.predicted_taken: dict[int, bool] = {}
        # One layer per unresolved branch, oldest first: (branch tag, {register: producer tag})
        # for renames done by instructions issued after that branch (and before the next one).
        self.pending: list[tuple[str, dict[str, str]]] = []

    # ------------------------------------------------------------------ issue
    def issue(self, state: TomasuloState) -> None:
        for _ in range(max(1, state.config.issue_width)):
            if not self._issue_one(state):
                break

    def _issue_one(self, state: TomasuloState) -> bool:
        """Issue program[state.pc]. Returns False if nothing could be issued."""
        if state.pc >= len(state.program):
            return False
        instr = state.program[state.pc]
        entry = state.free_entry(instr.station_type)
        if entry is None:
            state.log.append(f"structural stall: no free {instr.station_type.value} "
                             f"station for {instr}")
            return False
        clash = self._address_clash(state, instr)
        if clash:
            state.log.append(f"address clash: {instr} waits for {clash} before issuing")
            return False

        entry.busy = True
        entry.instr = instr
        # sources BEFORE the destination rename (ADDI R1, R1, #8 reads the old R1)
        entry.vj, entry.qj = self._read_source(state, instr.rs)
        entry.vk, entry.qk = self._read_source(state, instr.rt)
        if instr.op in LOADS or instr.op in STORES:
            entry.address = instr.imm   # offset now; P4 adds the base when it executes

        row = state.new_row(instr)
        entry.seq = row.seq
        entry.issue_cycle = state.cycle

        if self.pending:  # an earlier branch is unresolved: don't let this one execute yet
            entry.blocked_by_branch = self.pending[-1][0]
            row.note = f"waiting for branch {entry.blocked_by_branch}"

        if instr.rd is not None and instr.op not in STORES and instr.op not in BRANCHES:
            self._rename(state, instr.rd, entry.tag)

        if instr.op in BRANCHES:
            self._issue_branch(state, instr, entry)
        else:
            state.pc += 1
        return True

    def _issue_branch(self, state: TomasuloState, instr: Instruction, entry: StationEntry) -> None:
        taken = self.predictor.predict(instr.pc)
        if taken and instr.target is None:
            raise ValueError(f"branch at pc {instr.pc} has no resolved target")
        self.predicted_taken[entry.seq] = taken
        state.pc = instr.target if taken else instr.pc + 1
        # everything issued from now on belongs to this branch's layer until it resolves
        self.pending.append((entry.tag, {}))
        state.log.append(f"{entry.tag} {instr} predicted {'taken' if taken else 'not taken'} "
                         f"(bits {self.predictor.snapshot()[instr.pc]})")

    def _address_clash(self, state: TomasuloState, instr: Instruction) -> str | None:
        """Address clash at issue (lecture/quiz rule). Returns what we wait for, or None.

        Only when this load/store's address is known now (base register ready). A load clashes
        with an older pending store; a store with an older pending load or store, when their
        bytes overlap. Ones that wrote back this cycle still count (they free up next cycle)."""
        if instr.op not in LOADS and instr.op not in STORES:
            return None
        base, tag = self._read_source(state, instr.rs)
        if tag is not None:
            return None                     # address unknown yet: the back end checks later
        start = int(base) + instr.imm
        end = start + access_size(instr.op)
        is_store = instr.op in STORES
        pending = []                        # (who, first byte, end, is_store)
        for e in state.busy_entries():
            if e.instr.op in LOADS | STORES and e.qj is None and e.vj is not None:
                a = int(e.vj) + e.instr.imm
                pending.append((e.tag, a, a + access_size(e.instr.op), e.instr.op in STORES))
        for cyc, a, a_end, st in state.mem_done_this_cycle:
            if cyc == state.cycle:
                pending.append(("a load/store writing back this cycle", a, a_end, st))
        for who, other_start, other_end, other_is_store in pending:
            if (is_store or other_is_store) and start < other_end and other_start < end:
                return who
        return None

    def _read_source(self, state: TomasuloState, reg: str | None) -> tuple[object, str | None]:
        """(value, None) if the register is ready, else (None, producer tag)."""
        if reg is None:
            return None, None
        if reg.upper() == "R0":
            return 0, None
        for _, renames in reversed(self.pending):   # newest held rename wins
            if reg.upper() in renames:
                return None, renames[reg.upper()]
        tag = state.regs.qi(reg)
        if tag is not None:
            return None, tag
        return state.regs.get(reg), None

    def _rename(self, state: TomasuloState, reg: str, tag: str) -> None:
        if reg.upper() == "R0":   # R0 is always 0, it never gets a producer
            return
        if self.pending:
            self.pending[-1][1][reg.upper()] = tag   # held until the branch resolves
        else:
            state.regs.set_qi(reg, tag)

    # ------------------------------------------------------- branch resolution
    def on_branch_resolved(self, state: TomasuloState, entry: StationEntry, taken: bool) -> None:
        instr = entry.instr
        if instr is None:
            return
        predicted = self.predicted_taken.pop(entry.seq, None)
        if predicted is None:   # not issued by us (shouldn't happen): use the current guess
            predicted = self.predictor.predict(instr.pc)
        old_bits = self.predictor.snapshot()[instr.pc] if instr.pc in self.predictor.table else "?"
        self.predictor.update(instr.pc, taken)
        new_bits = self.predictor.snapshot()[instr.pc]

        layer = next((i for i, (tag, _) in enumerate(self.pending) if tag == entry.tag), None)
        outcome = "taken" if taken else "not taken"

        if predicted == taken:
            if layer is not None:
                _, renames = self.pending.pop(layer)
                for reg, tag in renames.items():   # the held renames become real
                    if layer > 0:   # an older branch still unresolved: hand them to its layer
                        self.pending[layer - 1][1][reg] = tag
                    else:
                        state.regs.set_qi(reg, tag)
            for e in state.entries():
                if e.busy and e.blocked_by_branch == entry.tag:
                    e.blocked_by_branch = self.pending[layer - 1][0] if layer else None
                    # the outcome is known this cycle, so they start executing next cycle
                    e.ready_cycle = max(e.ready_cycle, state.cycle)
                    if state.row(e).note.startswith("waiting for branch"):
                        state.row(e).note = ""
            state.row(entry).note = f"{outcome}, predicted correctly; bits {old_bits} -> {new_bits}"
            state.log.append(f"{entry.tag} {instr} {outcome}: prediction correct")
            return

        # ---- misprediction: flush everything issued after the branch ----
        flushed = 0
        for e in state.busy_entries():
            if e.seq > entry.seq:
                row = state.row(e)
                row.flushed = True
                row.note = f"flushed ({entry.tag} mispredicted)"
                self.predicted_taken.pop(e.seq, None)
                e.clear()
                flushed += 1
        # the renames held for this branch and any younger branch were all made by flushed
        # instructions; dropping them is the whole "register repair"
        if layer is not None:
            del self.pending[layer:]
        state.pc = instr.target if taken else instr.pc + 1
        state.row(entry).note = (f"{outcome}, MISPREDICTED, flushed {flushed}; "
                                 f"bits {old_bits} -> {new_bits}")
        state.log.append(f"{entry.tag} {instr} {outcome}: misprediction, flushed {flushed} "
                         f"instruction(s), next pc {state.pc}")
