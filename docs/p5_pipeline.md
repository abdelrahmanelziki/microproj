# P5 – Regular in-order pipeline (report notes)

Code: `sim/pipeline/engine.py`. Same inputs as Tomasulo (program + settings) and the same
output (one Snapshot per cycle), so the GUI shows both modes the same way.

## Stages

| Stage | Cycles | What happens |
|---|---|---|
| IF | 1 | fetch; branches are predicted here |
| ID | 1 (+ stalls) | waits here while a source register isn't ready (RAW) |
| EX | user latency of the op | loads/stores: 1 cycle to compute the address |
| MEM | loads/stores: cache time (hit, or hit + miss penalty); others: 1 | data cache access |
| WB | 1 | write the register file |

* At most **one instruction per stage**.
* **One EX unit, not pipelined**: a 10-cycle MUL.D blocks EX for 10 cycles and everything
  behind it waits. This is the main difference from Tomasulo.

## One cycle in the code

1. `move()` – go from WB back to IF. An instruction moves to the next stage when it has
   finished its cycles in this stage **and** the next stage is empty. Going back to front means
   a stage emptied this cycle can be refilled this cycle, like a real pipeline. ID → EX also
   needs every source ready.
2. `work()` – every instruction spends one cycle in its stage. On its last cycle the stage's
   job is done (`finish()`): EX computes, MEM reads/writes the cache, WB writes the register.

## Hazards

* **RAW** – stall in ID. **With forwarding**: a value can be used from the cycle after it is
  made – ALU results at the end of EX, load results at the end of MEM. `producer()` finds the
  youngest instruction ahead that writes the register, `read()` takes its value directly.
* **WAR / WAW** – cannot happen: operands are read (entering EX) and registers written (WB)
  in program order, one instruction per stage.
* **Address clashes** – cannot happen: only one instruction is in MEM at a time, in order.

## Branches

* Same 2-bit predictor as Tomasulo (starts at 11 = strongly taken), so both modes are
  compared fairly. Predicted at IF: taken → fetch the target next.
* Resolved at the end of EX. Wrong guess → the instructions in IF and ID are on the wrong path:
  they are flushed (they never reached EX, so they changed nothing) and fetching restarts from
  the correct address.

## Pipeline vs Tomasulo (cycles, cache 256 B / 16 B blocks)

| Program | Pipeline | Tomasulo |
|---|---|---|
| example_loop | 94 | 51 |
| cache_misses | 41 | 22 |
| hazards_no_loop | 71 | 56 |
| nested_branches | 29 | 38 |

Tomasulo wins when long operations or cache misses can overlap. `nested_branches` is the
exception: our Tomasulo lets nothing after a branch start executing until the branch writes
back, while the pipeline knows the outcome right after EX.
