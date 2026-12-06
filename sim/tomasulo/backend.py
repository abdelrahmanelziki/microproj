"""Tomasulo back end: execute, memory, address clashes and the CDB.   OWNER: P4

Read sim/tomasulo/state.py first (cycle rules).

execute(state):
  * for each busy entry not yet started: may start if operands_ready, ready_cycle < cycle,
    issue_cycle < cycle, blocked_by_branch is None, and (loads/stores) no address clash
  * latency: ALU/branch -> config.latency_of(LATENCY_KEY[op]);
             loads/stores -> address = vj + address, then state.cache.access(addr, size, cycle)
  * count `remaining` down; when it hits 0 set exec_end = cycle and compute `result`
    (sim.alu.compute / branch_taken; loads: decode(op, cache.read(...)))
  * keep the timeline row (state.row(entry)) exec_start / exec_end / note up to date

Address clashes (memory hazards through the same address) - decide and document:
  * a load must not read an address an EARLIER store still has to write
  * a store must not write before an EARLIER load/store to the same address is done
  * simple valid approach: compute effective addresses in issue order and block
    the younger access while an older one to an overlapping address is pending

write_back(state):
  * candidates: entries with exec_end < cycle that have not written yet
  * only config.cdb_count results per cycle -> pick by a rule (e.g. oldest seq first) and
    document it; the others wait
  * broadcast: every station with qj/qk == tag takes the value (ready_cycle = cycle);
    every register with qi == tag takes the value and qi = None
  * stores write the cache here (cache.write(addr, encode(op, vk))) and need no CDB
  * branches need no CDB: call self.on_branch_resolved(state, entry, entry.result)
  * set row.write = cycle, append "TAG -> value" to state.cdb_this_cycle, clear the entry
"""
from __future__ import annotations

from typing import Callable

from sim.tomasulo.state import StationEntry, TomasuloState

BranchHook = Callable[[TomasuloState, StationEntry, bool], None]


class Backend:
    def __init__(self, on_branch_resolved: BranchHook) -> None:
        self.on_branch_resolved = on_branch_resolved

    def execute(self, state: TomasuloState) -> None:
        raise NotImplementedError("P4: execute stage")

    def write_back(self, state: TomasuloState) -> None:
        raise NotImplementedError("P4: write-back / CDB")
