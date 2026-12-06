"""Tomasulo front end: issue, register renaming, branch prediction and flush.   OWNER: P3

Read sim/tomasulo/state.py first (cycle rules).

issue(state), called once per cycle, AFTER execute:
  * take program[state.pc]; stop if past the end
  * find a free entry of instr.station_type (state.free_entry); none free -> structural stall
  * fill the entry: for every source register, copy its value (regs.get) if regs.qi(reg) is
    None, else store the tag in qj/qk.   Stores: rs (base) -> vj/qj, rt (value) -> vk/qk.
    Loads/stores: address = instr.imm (P4 adds the base when it executes)
  * rename the destination: regs.set_qi(instr.rd, entry.tag)  (not for stores/branches)
  * entry.seq / timeline: row = state.new_row(instr); entry.seq = row.seq; issue_cycle = state.cycle
  * if an earlier branch is still unresolved, set entry.blocked_by_branch = that branch's tag
  * next pc: branches use the predictor (taken -> instr.target, else pc + 1)

on_branch_resolved(state, entry, taken), called by the back end when a branch finishes:
  * predictor.update(...)
  * clear blocked_by_branch on entries that waited for this branch
  * misprediction: flush every entry issued after the branch (seq > branch seq):
      - clear the entries, mark their timeline rows flushed=True
      - fix register Qi: any register whose qi is a flushed tag must point back to the
        youngest surviving producer, or None  (this is the tricky part, document it)
      - set state.pc to the correct next pc
"""
from __future__ import annotations

from sim.tomasulo.predictor import TwoBitPredictor
from sim.tomasulo.state import StationEntry, TomasuloState


class Frontend:
    def __init__(self, state: TomasuloState) -> None:
        self.predictor = TwoBitPredictor()
        state.predictor = self.predictor

    def issue(self, state: TomasuloState) -> None:
        raise NotImplementedError("P3: issue stage")

    def on_branch_resolved(self, state: TomasuloState, entry: StationEntry, taken: bool) -> None:
        raise NotImplementedError("P3: branch resolution / flush")
