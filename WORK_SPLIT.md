# Work split (6 people)

Deadline: **10/12/2026 23:59**. Everyone must be able to explain the whole design in the evaluation,
so read `sim/isa.py`, `sim/snapshot.py` and `sim/tomasulo/state.py` even if they're not yours.

## How we stay independent

The **shared contracts** are already written and working. Each person codes against them, not against
someone else's unfinished code:

| Shared file | What it fixes |
|---|---|
| `sim/isa.py` | opcodes, `Instruction` fields, station type per op, latency key per op, memory encode/decode |
| `sim/config.py` | every user input (`SimConfig`) |
| `sim/snapshot.py` | everything the GUI displays for one cycle |
| `sim/tomasulo/state.py` | stations, tags, timeline, **cycle rules** |
| `sim/registers.py`, `sim/alu.py`, `sim/memory/memory.py` | done, everyone uses them |
| `sim/testing.py` | `FakeCache`, `make_state`, `ins()` so you can test without the others |
| `gui/fake_engine.py` | fake snapshots so the GUI works before any engine does |

**Don't change a shared file on your own.** Post in the group first; if agreed, one person changes it in its own PR.

## Who does what

| # | Owner | Files | Done when | Needs from others |
|---|---|---|---|---|
| P1 | Parser + reference + test programs | `sim/parser.py`, `sim/reference.py`, `programs/*.asm`, `tests/test_parser.py`, `tests/test_integration.py` | parser tests green; ≥8 test programs (RAW, WAR, WAW, loop, nested branches, address clash, cache misses, full stations) | nothing |
| P2 | Data cache | `sim/memory/cache.py`, `tests/test_cache.py` | cache tests green; addressing/LRU/write policy written up for the report | nothing |
| P3 | Tomasulo front end | `sim/tomasulo/frontend.py`, `sim/tomasulo/predictor.py`, `tests/test_frontend.py` | issue, renaming, structural stalls, 2-bit predictor, **flush on misprediction** with Qi repair | nothing (uses `make_state`) |
| P4 | Tomasulo back end | `sim/tomasulo/backend.py`, `tests/test_backend.py` | execute timing, loads/stores via cache, **address clashes**, **CDB conflicts**, calls branch hook | nothing (uses `make_state`, `FakeCache`) |
| P5 | Regular pipeline mode | `sim/pipeline/*`, `tests/test_pipeline.py` | in-order engine producing Snapshots, matches reference | nothing (uses `ins()`, `FakeCache`) |
| P6 | GUI | `gui/*` | config form for every `SimConfig` field, file loading, Next/Back/Run/Reset, tables for every Snapshot field | nothing (uses `--fake`) |

Only P3 ↔ P4 share one seam: the back end calls `on_branch_resolved(state, entry, taken)` and the
front end sets `entry.blocked_by_branch`. Agree on that on day 1, then work apart.

## Report (each owner writes their part)

| Section | Owner |
|---|---|
| Code structure, how to run, test cases table | P1 |
| Addressing strategy, cache locations, hit/miss rules | P2 |
| Branch approach: predictor, what is issued after a branch, flush | P3 |
| Address clashes and two results on the bus in one cycle | P4 |
| Regular pipeline vs Tomasulo comparison | P5 |
| GUI walkthrough with screenshots | P6 |

## Suggested timeline

- **Day 1 (6/12)**: read the contracts, ask questions, P3+P4 agree on the branch seam.
- **Day 2–3**: own module + its tests green.
- **Day 3**: P1's parser merged first (everyone's real-program runs need it).
- **Day 4 (9/12)**: integration: `pytest tests/test_integration.py` and GUI on real engines, fix bugs together.
- **Day 5 (10/12)**: report, zip as `TeamXX` (report + source + names/IDs/tutorials txt), submit.

## Git rules

- Branch per person: `p1-parser`, `p2-cache`, `p3-frontend`, `p4-backend`, `p5-pipeline`, `p6-gui`.
- Small PRs into `main`; `pytest` must pass (unfinished parts show as *skipped*, that's fine).
- Only touch your own files. Need something in someone else's file? Ask them.
