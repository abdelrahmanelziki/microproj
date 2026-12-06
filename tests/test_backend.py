"""P4 - execute, write-back, CDB, address clashes. Builds state by hand, no parser needed."""
from sim.isa import Op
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
