# Report section: Regular in-order pipeline (P5)

Code: `sim/pipeline/engine.py` · Tests: `tests/test_pipeline.py`, `tests/test_practice7.py`,
`tests/test_requirements.py`

## 1. What it is for

The project asks that the simulator "also be able to simulate the code if no out-of-order
execution was available (Regular pipeline)". The pipeline mode runs the same program with
the same settings as Tomasulo (latencies, cache, preloaded registers and memory) and returns
the same kind of output, one `Snapshot` per cycle. The GUI therefore shows both modes the same
way, and the cycle counts of the two can be compared directly.

## 2. Approach

The classic 5-stage MIPS pipeline from the lectures:

| Stage | Cycles spent there | What happens |
|---|---|---|
| IF | 1 | fetch the next instruction; branches are predicted here |
| ID | 1, plus stalls | decode; waits while a source register is not ready (RAW) |
| EX | the latency the user entered (loads/stores: 1, for the address) | compute |
| MEM | loads/stores: the cache time (hit latency, or hit latency + miss penalty); others: 1 | data cache access |
| WB | 1 | write the register file |

Rules:

* **One instruction per stage, except EX.** The execution units are pipelined, as in the
  lectures and Practice Assignment 7: a new instruction can enter EX every cycle, even while
  a 10-cycle MUL.D is still in it. EX is a list of instructions, oldest first.
* **Instructions start EX in program order and leave EX in program order.** A short ADD that
  finishes before an older MUL.D waits in EX until the MUL.D has gone to MEM. So MEM and WB
  stay in program order. This is what makes the mode "no out-of-order execution".
* **Forwarding.** A value can be used in the cycle after it is produced: ALU results after EX,
  load results after MEM.

## 3. Code structure

All of it is one class, `PipelineEngine`, with the same interface as the Tomasulo engine
(`step()`, `is_done()`, `snapshot()`), created through `sim/engine_api.py`.

* `self.st` holds the instruction in IF, ID, MEM and WB (or `None`); `self.ex` is the list of
  instructions in EX. Each instruction is a `Slot`: the instruction, its timeline row, the
  cycles `left` in the current stage, its operand values `a` and `b`, the memory address, the
  `result`, and `ready_at`, the cycle the result was made.
* One cycle (`step()`) does two things:
  1. `move()` moves instructions forward, going from WB back to IF. An instruction moves when
     it has finished its cycles in its stage and the next stage is empty. Going back to front
     means a stage emptied this cycle can be filled again this same cycle, as in real
     hardware. ID → EX also needs every source ready; EX → MEM takes only the oldest in EX.
  2. `work()` gives every instruction one cycle in its stage. On its last cycle, `finish()`
     does the stage's job: EX computes (or works out the address, or resolves a branch), MEM
     reads or writes the cache, WB writes the register.
* `producer(reg)` finds the youngest instruction ahead that writes a register; `raw_stall()`
  decides if ID must wait for it; `read()` takes the forwarded value or reads the register file.
* It reuses the shared parts: the ALU (`sim/alu.py`), the register files, main memory, the
  data cache (P2) and the 2-bit predictor (P3).

## 4. Hazards

* **RAW**: the instruction waits in ID until the producer has made the value, then takes it
  by forwarding. An ALU result is ready the cycle after EX; a load is ready the cycle after MEM
  (the load-use stall).
* **WAR / WAW**: cannot happen. Operands are read when entering EX and registers are written
  in WB, both in program order.
* **Address clashes**: cannot happen. Only one instruction is in MEM at a time, in program
  order, so every load sees every older store.
* **Structural**: one instruction per stage (IF, ID, MEM, WB). EX never blocks, because the
  units are pipelined.

## 5. Branches

* The same 2-bit predictor as Tomasulo, one counter per branch, starting at 11 (strongly
  taken), so both modes are compared fairly. The prediction is made in IF: if it says taken,
  the next fetch is from the target.
* The branch is resolved at the end of EX. If the guess was wrong, the instructions behind it
  in EX, ID and IF are on the wrong path: they are marked flushed (shown in grey in the GUI),
  removed, and fetching restarts at the right address. They changed nothing, because nothing
  can leave EX before the older branch, so they never reached MEM or WB.

## 6. Worked example: Practice Assignment 7

Settings: MUL 6 cycles, ADD 4 cycles. The model answer's table and ours are identical
(26 cycles):

| Instruction | ID | EX | WB |
|---|---|---|---|
| MUL.D F3, F1, F2 | 2 | 3–8 | 10 |
| ADD.D F5, F3, F4 | 3 | 9–12 | 14 |
| ADD.D F7, F2, F6 | 9 | 10–13 | 15 |
| ADD.D F10, F8, F9 | 10 | 11–14 | 16 |
| MUL.D F11, F7, F10 | 11 | 15–20 | 22 |
| ADD.D F5, F5, F11 | 15 | 21–24 | 26 |

The second ADD.D waits in ID for F3 (RAW). Two ADDs are in EX together in cycles 10–12
(pipelined units). The second MUL.D waits for F10, which is forwarded at the end of cycle 14.

## 7. Pipeline vs Tomasulo

Default latencies and station sizes, 256-byte cache with 16-byte blocks:

| Program | Pipeline | Tomasulo |
|---|---|---|
| example_loop (the PDF's example) | 94 | 65 |
| cache_misses | 41 | 22 |
| hazards_no_loop | 78 | 66 |
| nested_branches | 29 | 42 |
| practice7_question (MUL 6, ADD 4) | 26 | 22 |

Tomasulo is faster when long operations and cache misses can overlap with independent work.
`nested_branches` is the exception: Tomasulo does not let instructions after a branch execute
until the branch writes back (no speculation), while the pipeline knows the outcome right
after EX.

## 8. Test cases

| Test | Checks |
|---|---|
| `test_raw_chain_final_values` | a chain of dependent instructions gives the right values |
| `test_independent_instructions_flow_one_per_cycle` | no stalls → one instruction finishes per cycle |
| `test_alu_result_is_forwarded_next_cycle` | forwarding after EX |
| `test_load_use_waits_for_mem` | the load-use stall |
| `test_ex_units_are_pipelined_but_leave_in_order` | several in EX, leaving in order |
| `test_misprediction_flushes_and_fixes_pc` | wrong guess → flush and refetch |
| `test_every_program_matches_reference` | every sample program gives the same registers and memory as a plain interpreter |
| `test_practice7.py` | the PA7 table above, cell by cell |
| `test_requirements.py` | every instruction, address clash and flush in both modes |
