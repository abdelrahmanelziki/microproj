"""P3 - issue, renaming, predictor, flush. Uses sim.testing, no cache/parser needed."""
from sim.isa import Op
from sim.testing import ins, make_state
from sim.tomasulo.frontend import Frontend
from sim.tomasulo.predictor import TwoBitPredictor


def test_predictor_saturates():
    p = TwoBitPredictor(initial_state=1)
    assert not p.predict(5)
    p.update(5, True); assert p.predict(5)
    p.update(5, True); p.update(5, False); assert p.predict(5)


def test_issue_renames_destination():
    st = make_state([ins(0, Op.MUL_D, "F2", "F0", "F4"), ins(1, Op.ADD_D, "F6", "F2", "F8")])
    fe = Frontend(st)
    st.cycle = 1; fe.issue(st)
    st.cycle = 2; fe.issue(st)
    assert st.regs.qi("F2") == "M1"
    add = st.by_tag("A1")
    assert add.qj == "M1" and add.qk is None
