# Report section: Graphical user interface (P6)

Code: `main.py`, `gui/app.py`, `gui/setup_panel.py`, `gui/sim_view.py` · Tests: `tests/test_gui.py`

## 1. Running it

```
python main.py          the simulator
python main.py --fake   the GUI on made-up data (used to build the GUI before the engines were done)
```

It uses only Python's standard library (tkinter), so nothing has to be installed. The window
opens maximized and the layout fits a 1280×720 screen (a 1920×1080 laptop at 150% scaling).

## 2. Approach

The GUI only shows things; it never simulates. It turns the user's input into a program and
a `SimConfig`, asks `sim/engine_api.py` for an engine (Tomasulo or the regular pipeline), and
draws the `Snapshot` the engine returns after each cycle. Both engines return the same kind of
snapshot, so one screen serves both modes. This kept the GUI independent of the other parts:
it was written and tested against a fake engine (`gui/fake_engine.py`) first.

Every snapshot is kept in a list (`history`). **Back** just shows an earlier snapshot, so the
user can go backwards and forwards through the cycles without running anything again.

## 3. Screens

### Setup tab (`gui/setup_panel.py`)

Everything the project lists as "variables that can be entered by the user":

| Group | Fields |
|---|---|
| Program | text box with the MIPS code; **Load program file...** opens a `.asm` / `.txt` file |
| Mode | Tomasulo (out of order) or Regular pipeline (in order) |
| Execution latency | ADD.D/ADD.S, SUB.D/SUB.S, MUL.D/MUL.S, DIV.D/DIV.S, ADDI, SUBI, BNE/BEQ |
| Station / buffer sizes | FP add/sub, FP mul/div, integer stations, load buffers, store buffers |
| Cache and bus | cache size, block size, hit latency, miss penalty, results on the CDB per cycle |
| Registers | preloaded values, e.g. `R5 = 16, F4 = 2.5` |
| Memory | preloaded doubles, e.g. `0 = 1.5` |

`read_config()` checks every field and turns it into a `SimConfig`. Bad input (a letter in a
number field, a cache smaller than one block, register F40, an unknown instruction) is shown
in a message box and nothing starts.

Design note: each field is stored under `(section, key)`. The key alone is not enough,
because `FP_ADD` is both a latency and a station type; keying by name alone made the two
boxes overwrite each other.

### Simulation tab (`gui/sim_view.py`, `gui/app.py`)

Buttons **Reset**, **Back**, **Next**, **Run to end**, and the ← / → keys. The title shows
the mode and the cycle number, and "finished" at the end.

| Area | Shows |
|---|---|
| Instructions | every instruction with its issue, execution start/end and write cycles, the loop iteration, and a note (e.g. "waiting for CDB", "data access: 8 cycles"). Green = wrote its result this cycle, grey = flushed |
| Reservation stations and buffers | (Tomasulo) every station grouped by type: Busy, Op, Vj, Vk, Qj, Qk, A, cycles left. Yellow = busy |
| Pipeline stages | (regular pipeline, replaces the stations) the instruction in IF, ID, EX (several), MEM, WB |
| Integer and FP registers | value and Qi. Green = changed this cycle, orange = waiting for a tag |
| This cycle | what went on the CDB, the predictor's bits for each branch, and the engine's messages (stalls, clashes, flushes) |
| Data cache | each line: valid, tag, block address, last used, the bytes; hit and miss counts |
| Instruction queue | the next instructions to issue |

This covers what the project asks the simulator to show every cycle: each reservation station
and buffer, the register file, the cache and the queue.

## 4. Code structure

| File | Contents |
|---|---|
| `main.py` | starts the GUI (`--fake` for the fake engine) |
| `gui/app.py` | `App`: the window, the two tabs, the buttons and the history of snapshots. `start()` parses the program and the form and creates the engine; parse errors and errors during a step are shown as messages instead of closing the program |
| `gui/setup_panel.py` | `SetupPanel`: the form, `read_config()` and the register/memory parser `parse_pairs()` |
| `gui/sim_view.py` | `SimView`: builds the tables once; `render(snapshot, previous)` fills them for one cycle. The previous snapshot is used to colour what changed |

## 5. Test cases (`tests/test_gui.py`)

| Test | Checks |
|---|---|
| `test_form_values_reach_the_config` | latencies, station sizes, cache fields and registers typed in the form reach the `SimConfig` (including the `FP_ADD` name clash above) |
| `test_practice7_runs_in_the_gui` | the PA7 program through the GUI in both modes: Back shows the earlier cycle, Run to end finishes at 22 (Tomasulo) and 26 (pipeline) cycles with no errors |
| `test_bad_input_shows_a_message_instead_of_crashing` | an unknown instruction and a non-number field show a message and start nothing |

The tests open the real window (hidden) and are skipped on a machine without a display.
