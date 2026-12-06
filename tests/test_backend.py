"""P4 - execute, write-back, CDB, address clashes. Builds state by hand, no parser needed."""
from sim.isa import Op
from sim.config import SimConfig
from sim.testing import ins, make_state
from sim.tomasulo.backend import Backend


def test_add_executes_and_broadcasts():
    st = make_state([ins(0, Op.ADD_D, "F2", "F0", "F4")])
    e = st.free_entry(st.program[0].station_type)
    row = st.new_row(st.program[0])
    e.busy, e.instr, e.seq, e.vj, e.vk, e.issue_cycle = True, st.program[0], row.seq, 1.0, 2.0, 1
    st.regs.set_qi("F2", e.tag)
    be = Backend(on_branch_resolved=lambda *a: None)
    latency = st.config.latencies["FP_ADD"]
    for c in range(2, 2 + latency + 1):
        st.cycle = c
        be.write_back(st)
        be.execute(st)
    assert st.regs.get("F2") == 3.0 and st.regs.qi("F2") is None
    assert row.write == 2 + latency


def _install(st, instruction, seq, vj, vk=None):
    entry = st.free_entry(instruction.station_type)
    row = st.new_row(instruction)
    entry.busy = True
    entry.instr = instruction
    entry.seq = row.seq
    entry.vj = vj
    entry.vk = vk
    entry.issue_cycle = 1
    return entry, row


def test_cdb_conflict_selects_oldest_result_first():
    st = make_state([
        ins(0, Op.ADD_D, "F2", "F0", "F4"),
        ins(1, Op.ADD_D, "F6", "F0", "F4"),
    ], SimConfig(cdb_count=1))
    first, first_row = _install(st, st.program[0], 0, 1.0, 2.0)
    second, second_row = _install(st, st.program[1], 1, 3.0, 4.0)
    st.regs.set_qi("F2", first.tag)
    st.regs.set_qi("F6", second.tag)
    backend = Backend(on_branch_resolved=lambda *args: None)

    for cycle in (2, 3):
        st.cycle = cycle
        backend.execute(st)
    st.cycle = 4
    backend.write_back(st)

    assert first_row.write == 4
    assert second_row.write is None
    assert second.busy and second_row.note == "waiting for CDB"
    assert st.cdb_this_cycle == [f"{first.tag} -> 3.0"]

    backend.execute(st)
    assert second.remaining == 0

    st.cycle = 5
    backend.write_back(st)
    assert second_row.write == 5
    assert st.regs.get("F6") == 7.0


def test_older_store_blocks_younger_load_to_same_address():
    st = make_state([
        ins(0, Op.S_D, rs="R1", rt="F4"),
        ins(1, Op.L_D, rd="F2", rs="R1"),
    ])
    store, store_row = _install(st, st.program[0], 0, 0, 12.5)
    load, load_row = _install(st, st.program[1], 1, 0)
    st.regs.set_qi("F2", load.tag)
    backend = Backend(on_branch_resolved=lambda *args: None)

    st.cycle = 2
    backend.execute(st)
    assert store.exec_start == 2
    assert load.exec_start is None
    assert "address clash" in load_row.note

    st.cycle = 3
    backend.execute(st)
    assert store.exec_end == 3
    assert load.exec_start is None

    st.cycle = 4
    backend.write_back(st)
    backend.execute(st)
    assert store_row.write == 4
    assert load.exec_start == 4

    st.cycle = 5
    backend.execute(st)
    st.cycle = 6
    backend.write_back(st)
    assert load_row.write == 6
    assert st.regs.get("F2") == 12.5


def test_branch_is_resolved_at_write_back_without_cdb():
    st = make_state([ins(0, Op.BNE, rs="R1", rt="R2", target=3)])
    st.config.initial_int_regs.update({"R1": 1, "R2": 0})
    st.regs.set("R1", 1)
    st.regs.set("R2", 0)
    branch, row = _install(st, st.program[0], 0, 1, 0)
    resolved = []
    backend = Backend(on_branch_resolved=lambda state, entry, taken: resolved.append(taken))

    st.cycle = 2
    backend.execute(st)
    assert branch.exec_end == 2
    assert resolved == []

    st.cycle = 3
    backend.write_back(st)
    assert resolved == [True]
    assert row.write == 3
    assert st.cdb_this_cycle == []
    assert not branch.busy
