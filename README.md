# Tomasulo Simulator (CSEN 702, Winter 2026)

GUI simulator of the Tomasulo algorithm (plus a regular in-order pipeline mode) for MIPS
FP/int ALU ops, loads/stores, branches with a 2-bit predictor, and a fully associative data cache.

Who does what: see [WORK_SPLIT.md](WORK_SPLIT.md).

## Setup

```
python -m venv .venv
.venv\Scripts\activate          # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
```

Python 3.10+. The GUI uses tkinter (ships with Python).

## Run

```
python main.py --fake                                 # GUI on made-up data
python main.py programs/example_loop.asm              # Tomasulo
python main.py programs/example_loop.asm --mode pipeline
python -m pytest -q                                   # unfinished parts show as skipped
```

## Layout

```
main.py                 entry point
sim/
  isa.py config.py snapshot.py registers.py alu.py engine_api.py testing.py   shared (done)
  parser.py reference.py                                                     P1
  memory/memory.py (done)   memory/cache.py                                  P2
  tomasulo/state.py engine.py (done)   frontend.py predictor.py              P3
  tomasulo/backend.py                                                        P4
  pipeline/engine.py                                                         P5
gui/app.py  gui/fake_engine.py (done)                                        P6
programs/               sample .asm programs
tests/                  one test file per owner + integration
```

## Data flow

```
.asm file --parser--> list[Instruction] --+
GUI form ----------------> SimConfig -----+--> Engine (Tomasulo | Pipeline)
                                                  step() -> Snapshot --> GUI tables
```

Per Tomasulo cycle: `write_back` → `execute` → `issue` (rules in `sim/tomasulo/state.py`).
