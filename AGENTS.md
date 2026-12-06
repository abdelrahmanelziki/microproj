# Instructions for AI coding assistants

This is a 6-person university project (CSEN 702 Tomasulo simulator, Python + tkinter).
Each person owns specific files. Read `WORK_SPLIT.md` and `README.md` before doing anything.

## 1. Find out who you are working for

Before your first edit, ask the person which owner they are (P1-P6), unless they already said.
Then look up their files in the table in `WORK_SPLIT.md`.

## 2. Only edit that owner's files

- Edit only the files listed for that owner (their module and their test file).
- If the task seems to need a change in another owner's file, **stop and tell the person**.
  Don't make the change yourself, and don't write a "temporary" version of someone else's part.
- To test without other people's code, use the stand-ins:
  `sim/testing.py` (`FakeCache`, `make_state`, `ins`) and `python main.py --fake` for the GUI.

## 3. Never change the shared contracts

These files are agreed on by the whole team. Don't edit them, even to "fix" or "improve" them:

`sim/isa.py`, `sim/config.py`, `sim/snapshot.py`, `sim/registers.py`, `sim/alu.py`,
`sim/engine_api.py`, `sim/testing.py`, `sim/memory/memory.py`, `sim/tomasulo/state.py`,
`sim/tomasulo/engine.py`, `gui/fake_engine.py`, `tests/conftest.py`, `tests/test_shared.py`

If one of them really needs a change, write down the exact change and why, and tell the person
to raise it in the group chat. One person then makes it in its own PR.

Keep the function signatures in the stubs. Other people's code calls them.

## 4. Follow the cycle rules

Tomasulo timing rules are in the docstring of `sim/tomasulo/state.py`
(order per cycle: write_back -> execute -> issue; the `ready_cycle` / `issue_cycle` /
`exec_end` rules; `blocked_by_branch`). Front end and back end must both follow them.

## 5. Before every commit

- Run `python -m pytest -q`. Skipped tests are fine (another part isn't done yet). Failures are not.
- Work on the owner's branch (`p1-parser`, `p2-cache`, `p3-frontend`, `p4-backend`,
  `p5-pipeline`, `p6-gui`), never directly on `main`.

## 6. The person must understand the code

Every team member is questioned on the code at the evaluation, and copying from other teams
gives a zero. So:
- explain what you wrote and why, in plain words, after each change
- keep the code simple and readable
- put design decisions the report needs (cache addressing, branch flush approach, address
  clashes, CDB conflicts) in comments and tell the person to add them to their report section
- never paste in code from other teams' projects or online Tomasulo simulators
