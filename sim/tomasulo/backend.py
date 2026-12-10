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

Address clashes:
  * compare byte ranges, so partially overlapping accesses conflict as well
    * a load waits for an older store; a store waits for older loads and stores
    * an older access with an unresolved base conservatively blocks the younger access
    * the older access is pending until write-back commits it and frees its station

write_back(state):
  * candidates: entries with exec_end < cycle that have not written yet
    * only config.cdb_count results per cycle; oldest issue sequence gets the bus first
  * broadcast: every station with qj/qk == tag takes the value (ready_cycle = cycle);
    every register with qi == tag takes the value and qi = None
  * stores write the cache here (cache.write(addr, encode(op, vk))) and need no CDB
  * branches need no CDB: call self.on_branch_resolved(state, entry, entry.result)
  * set row.write = cycle, append "TAG -> value" to state.cdb_this_cycle, clear the entry
"""
from __future__ import annotations

from typing import Callable

from sim.alu import branch_taken, compute, effective_address
from sim.isa import BRANCHES, LATENCY_KEY, LOADS, STORES, access_size, decode, encode
from sim.tomasulo.state import StationEntry, TomasuloState

BranchHook = Callable[[TomasuloState, StationEntry, bool], None]


class Backend:
    def __init__(self, on_branch_resolved: BranchHook) -> None:
        self.on_branch_resolved = on_branch_resolved

    def execute(self, state: TomasuloState) -> None:
      for entry in state.busy_entries():
        if (entry.exec_end is not None or not entry.operands_ready or entry.ready_cycle >= state.cycle
            or entry.issue_cycle >= state.cycle or entry.blocked_by_branch is not None):
          continue

        instr = entry.instr
        if instr is None:
          continue

        if entry.remaining is None:
          if instr.op in LOADS or instr.op in STORES:
            address = effective_address(int(entry.vj), instr.imm)
            blocker = self._address_blocker(state, entry, address)
            if blocker is not None:
              state.row(entry).note = f"waiting on {blocker.tag} (address clash)"
              continue
            entry.address = address
            latency = state.cache.access(address, access_size(instr.op), state.cycle)
            state.row(entry).note = f"data access: {latency} cycles"
          else:
            latency = state.config.latency_of(LATENCY_KEY[instr.op])

          entry.remaining = max(1, int(latency))
          entry.exec_start = state.cycle
          state.row(entry).exec_start = state.cycle

        entry.remaining -= 1
        if entry.remaining != 0:
          continue

        entry.exec_end = state.cycle
        state.row(entry).exec_end = state.cycle
        if instr.op in BRANCHES:
          entry.result = branch_taken(instr.op, int(entry.vj), int(entry.vk))
        elif instr.op in LOADS:
          entry.result = decode(instr.op, state.cache.read(entry.address, access_size(instr.op)))
        elif instr.op not in STORES:
          entry.result = compute(instr.op, entry.vj, entry.vk, instr.imm)

    def write_back(self, state: TomasuloState) -> None:
      ready = [entry for entry in state.busy_entries()
           if entry.exec_end is not None and entry.exec_end < state.cycle]

      for entry in ready:
        instr = entry.instr
        if instr is None:
          continue
        if instr.op in STORES:
          state.mem_done_this_cycle.append(
            (state.cycle, entry.address, entry.address + access_size(instr.op), True))
          state.cache.write(entry.address, encode(instr.op, entry.vk))
          state.row(entry).write = state.cycle
          state.log.append(f"{entry.tag} stored to address {entry.address}")
          entry.clear()
        elif instr.op in BRANCHES:
          self.on_branch_resolved(state, entry, bool(entry.result))
          state.row(entry).write = state.cycle
          entry.clear()

      candidates = [entry for entry in state.busy_entries()
              if entry.instr is not None
              and entry.instr.op not in STORES | BRANCHES
              and entry.exec_end is not None and entry.exec_end < state.cycle]
      for entry in candidates[state.config.cdb_count:]:
        state.row(entry).note = "waiting for CDB"

      for entry in candidates[:state.config.cdb_count]:
        if entry.instr.op in LOADS:
          state.mem_done_this_cycle.append(
            (state.cycle, entry.address, entry.address + access_size(entry.instr.op), False))
        value = entry.result
        state.cdb_this_cycle.append(f"{entry.tag} -> {value}")
        for waiting in state.entries():
          if waiting.qj == entry.tag:
            waiting.vj, waiting.qj = value, None
            waiting.ready_cycle = state.cycle
          if waiting.qk == entry.tag:
            waiting.vk, waiting.qk = value, None
            waiting.ready_cycle = state.cycle
        for register in state.regs.names():
          if state.regs.qi(register) == entry.tag:
            state.regs.set(register, value)
            state.regs.set_qi(register, None)
        state.row(entry).write = state.cycle
        entry.clear()

    @staticmethod
    def _address_blocker(state: TomasuloState, entry: StationEntry, address: int) -> StationEntry | None:
      instr = entry.instr
      if instr is None:
        return None
      candidate_is_store = instr.op in STORES
      candidate_end = address + access_size(instr.op)

      for older in state.busy_entries():
        if older.seq >= entry.seq:
          break
        older_instr = older.instr
        if older_instr is None or older_instr.op not in LOADS | STORES:
          continue
        if not candidate_is_store and older_instr.op not in STORES:
          continue

        if older.qj is not None or older.vj is None:
          return older
        older_address = effective_address(int(older.vj), older_instr.imm)
        older_end = older_address + access_size(older_instr.op)
        if address < older_end and older_address < candidate_end:
          return older
      return None
