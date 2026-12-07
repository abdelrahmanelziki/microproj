"""P3 - issue, renaming, predictor, flush. Uses sim.testing, no cache/parser needed.

Unit tests call Frontend directly. The "run" tests also use P4's Backend with make_state
(FakeCache) so we see the whole Tomasulo loop: write_back -> execute -> issue.
"""
import pytest

from sim.config import SimConfig
from sim.isa import Op, StationType
from sim.reference import run_reference
from sim.testing import ins, make_state
from sim.tomasulo.backend import Backend
from sim.tomasulo.frontend import Frontend
from sim.tomasulo.predictor import TwoBitPredictor


def cycle(st, fe, be=None):
    """One engine cycle, in the same order as TomasuloEngine.step."""
    st.cycle += 1
    st.cdb_this_cycle, st.log = [], []
    if be is not None:
        be.write_back(st)
        be.execute(st)
    fe.issue(st)


def run(program, config=None, max_cycles=500):
    st = make_state(program, config)
    fe = Frontend(st)
    be = Backend(fe.on_branch_resolved)
    while not st.finished():
        assert st.cycle < max_cycles, "deadlock"
        cycle(st, fe, be)
    return st, fe


# ------------------------------------------------------------------ predictor
def test_predictor_saturates():
    p = TwoBitPredictor(initial_state=1)
    assert not p.predict(5)
    p.update(5, True); assert p.predict(5)
    p.update(5, True); p.update(5, False); assert p.predict(5)


def test_predictor_starts_at_11():
    p = TwoBitPredictor()
    assert p.state(7) == 3 and p.predict(7)
    assert p.snapshot() == {7: "11 strongly taken"}


@pytest.mark.parametrize("start, taken, predicted, after", [
    (0, True, False, 1), (0, False, False, 0),
    (1, True, False, 2), (1, False, False, 0),
    (2, True, True, 3),  (2, False, True, 1),
    (3, True, True, 3),  (3, False, True, 2),
])
def test_predictor_every_state_and_outcome(start, taken, predicted, after):
    p = TwoBitPredictor(initial_state=start)
    assert p.predict(0) is predicted
    p.update(0, taken)
    assert p.state(0) == after


def test_predictor_never_leaves_00_to_11():
    p = TwoBitPredictor()
    for _ in range(10):
        p.update(0, True)
    assert p.state(0) == 3
    for _ in range(10):
        p.update(0, False)
    assert p.state(0) == 0
    assert p.snapshot() == {0: "00 strongly not taken"}


def test_predictor_rejects_bad_state():
    with pytest.raises(ValueError):
        TwoBitPredictor(initial_state=4)


# ---------------------------------------------------------------------- issue
def test_issue_renames_destination():
    st = make_state([ins(0, Op.MUL_D, "F2", "F0", "F4"), ins(1, Op.ADD_D, "F6", "F2", "F8")])
    fe = Frontend(st)
    st.cycle = 1; fe.issue(st)
    st.cycle = 2; fe.issue(st)
    assert st.regs.qi("F2") == "M1"
    add = st.by_tag("A1")
    assert add.qj == "M1" and add.qk is None


def test_basic_issue_into_int_station():
    st = make_state([ins(0, Op.ADDI, "R1", "R5", imm=5)], SimConfig(initial_int_regs={"R5": 7}))
    fe = Frontend(st)
    cycle(st, fe)
    e = st.by_tag("I1")
    assert e.busy and e.instr.op == Op.ADDI and e.type == StationType.INT
    assert (e.vj, e.qj, e.vk, e.qk) == (7, None, None, None)
    assert e.issue_cycle == 1 and e.seq == 0 and e.blocked_by_branch is None
    assert st.timeline[0].issue == 1
    assert st.regs.qi("R1") == "I1" and st.pc == 1


def test_load_and_store_fields():
    st = make_state([ins(0, Op.L_D, "F0", "R1", imm=8),
                     ins(1, Op.S_D, rs="R2", rt="F0", imm=16)],
                    SimConfig(initial_int_regs={"R1": 100, "R2": 200}))
    fe = Frontend(st)
    cycle(st, fe); cycle(st, fe)
    load, store = st.by_tag("L1"), st.by_tag("S1")
    assert (load.vj, load.address) == (100, 8)
    assert st.regs.qi("F0") == "L1"
    assert (store.vj, store.qj, store.vk, store.qk, store.address) == (200, None, None, "L1", 16)
    assert st.regs.qi("R2") is None          # a store renames nothing


def test_raw_waits_for_producer_tag():
    st = make_state([ins(0, Op.ADDI, "R1", "R0", imm=5), ins(1, Op.ADDI, "R2", "R1", imm=3)])
    fe = Frontend(st)
    cycle(st, fe); cycle(st, fe)
    assert st.by_tag("I2").qj == "I1" and st.by_tag("I2").vj is None


def test_reads_old_value_before_renaming_own_destination():
    st = make_state([ins(0, Op.ADDI, "R1", "R1", imm=8)], SimConfig(initial_int_regs={"R1": 4}))
    fe = Frontend(st)
    cycle(st, fe)
    assert st.by_tag("I1").vj == 4 and st.by_tag("I1").qj is None
    assert st.regs.qi("R1") == "I1"


def test_waw_latest_writer_wins():
    prog = [ins(0, Op.ADDI, "R1", "R0", imm=5), ins(1, Op.ADDI, "R1", "R0", imm=10)]
    st = make_state(prog)
    fe = Frontend(st)
    cycle(st, fe); cycle(st, fe)
    assert st.regs.qi("R1") == "I2"
    first = st.by_tag("I1")                  # first writer untouched
    assert first.busy and first.instr.imm == 5 and first.vj == 0
    st, _ = run(prog)
    assert st.regs.get("R1") == 10


def test_war_reader_keeps_its_value():
    prog = [ins(0, Op.ADDI, "R2", "R1", imm=5), ins(1, Op.ADDI, "R1", "R0", imm=10)]
    st = make_state(prog, SimConfig(initial_int_regs={"R1": 4}))
    fe = Frontend(st)
    cycle(st, fe); cycle(st, fe)
    assert st.by_tag("I1").vj == 4 and st.by_tag("I1").qj is None
    assert st.regs.qi("R1") == "I2"
    st, _ = run(prog, SimConfig(initial_int_regs={"R1": 4}))
    assert st.regs.get("R2") == 9 and st.regs.get("R1") == 10


def test_r0_is_never_renamed():
    st = make_state([ins(0, Op.ADDI, "R0", "R0", imm=5), ins(1, Op.ADDI, "R2", "R0", imm=1)])
    fe = Frontend(st)
    cycle(st, fe); cycle(st, fe)
    assert st.regs.qi("R0") is None
    assert st.by_tag("I2").vj == 0 and st.by_tag("I2").qj is None


def test_full_station_stalls_in_order():
    cfg = SimConfig()
    cfg.station_sizes[StationType.INT] = 2
    prog = [ins(i, Op.ADDI, f"R{i + 1}", "R0", imm=i) for i in range(3)] + \
           [ins(3, Op.ADD_D, "F2", "F4", "F6")]
    st = make_state(prog, cfg)
    fe = Frontend(st)
    cycle(st, fe); cycle(st, fe); cycle(st, fe)
    assert st.pc == 2 and len(st.timeline) == 2     # third ADDI stalled ...
    assert any("structural stall" in m for m in st.log)
    assert not st.by_tag("A1").busy                  # ... and nothing behind it issued
    st, _ = run(prog, cfg)                           # stations free up, everything finishes
    assert [st.regs.get(f"R{i}") for i in (1, 2, 3)] == [0, 1, 2]


def test_issue_width_two():
    cfg = SimConfig(issue_width=2)
    st = make_state([ins(0, Op.ADDI, "R1", "R0", imm=1), ins(1, Op.ADDI, "R2", "R1", imm=1)], cfg)
    fe = Frontend(st)
    cycle(st, fe)
    assert st.pc == 2 and st.by_tag("I2").qj == "I1"


# ------------------------------------------------------------------- branches
LOOP = [ins(0, Op.ADDI, "R1", "R1", imm=1),
        ins(1, Op.BNE, rs="R1", rt="R2", target=0),
        ins(2, Op.ADDI, "R3", "R0", imm=7)]


def issue_branch_and_followers(n_after):
    """Issue LOOP's ADDI, BNE (predicted taken -> pc 0) and n_after wrong-or-right-path ones."""
    cfg = SimConfig(initial_int_regs={"R2": 5})
    cfg.station_sizes[StationType.INT] = 6
    st = make_state(LOOP, cfg)
    fe = Frontend(st)
    for _ in range(2 + n_after):
        cycle(st, fe)
    return st, fe


def test_after_branch_issue_follows_prediction_and_is_blocked():
    st, fe = issue_branch_and_followers(1)
    bne, nxt = st.by_tag("I2"), st.by_tag("I3")
    assert fe.predicted_taken[bne.seq] is True       # bits 11 -> predict taken
    assert nxt.instr.pc == 0                          # fetched from the target
    assert nxt.blocked_by_branch == "I2"
    assert bne.blocked_by_branch is None
    # the held rename: register file still says I1, the next reader sees I3
    assert st.regs.qi("R1") == "I1"
    assert nxt.qj == "I1"
    assert fe._read_source(st, "R1") == (None, "I3")


def test_blocked_entry_does_not_execute():
    st, fe = issue_branch_and_followers(1)
    be = Backend(fe.on_branch_resolved)
    st.by_tag("I3").qj, st.by_tag("I3").vj = None, 0     # pretend its operand is ready
    be.execute(st); st.cycle += 1; be.execute(st)
    assert st.by_tag("I3").exec_start is None


def test_correct_prediction_does_not_flush():
    st, fe = issue_branch_and_followers(2)
    bne = st.by_tag("I2")
    st.cycle += 1
    fe.on_branch_resolved(st, bne, True)
    assert not any(r.flushed for r in st.timeline)
    assert st.by_tag("I3").busy and st.by_tag("I4").busy
    assert st.by_tag("I3").blocked_by_branch is None
    assert st.by_tag("I4").blocked_by_branch is None
    assert st.by_tag("I3").ready_cycle == st.cycle    # starts executing next cycle
    assert st.regs.qi("R1") == "I3"                   # held rename made real
    assert st.by_tag("I4").instr.op == Op.BNE         # follower 2 is the BNE again:
    assert fe.pending == [("I4", {})]                 # still unresolved, keeps its own layer
    assert fe.predictor.state(1) == 3                 # 11 stays 11
    assert st.pc == 0                                 # still on the predicted path


def test_misprediction_flushes_and_resumes_correct_path():
    st, fe = issue_branch_and_followers(2)
    bne = st.by_tag("I2")
    st.cycle += 1
    fe.on_branch_resolved(st, bne, False)
    assert not st.by_tag("I3").busy and not st.by_tag("I4").busy
    assert [r.flushed for r in st.timeline] == [False, False, True, True]
    assert st.by_tag("I1").busy                       # older instruction survives
    assert st.regs.qi("R1") == "I1"                   # register file never saw I3
    assert st.pc == 2 and fe.pending == []
    assert fe.predictor.state(1) == 2                 # 11 -> 10
    fe.issue(st)                                      # same cycle: right path issues
    assert st.timeline[-1].pc == 2 and st.timeline[-1].issue == st.cycle
    assert st.by_tag("I2").busy is True               # (branch entry: P4 clears it)


def test_misprediction_predicted_not_taken():
    """Bits 00 -> predict not taken, actually taken: flush the fall-through, go to target."""
    cfg = SimConfig(initial_int_regs={"R2": 5})
    cfg.station_sizes[StationType.INT] = 6
    st = make_state(LOOP, cfg)
    fe = Frontend(st)
    fe.predictor.table[1] = 0
    for _ in range(3):
        cycle(st, fe)
    assert st.timeline[-1].pc == 2                    # fall-through issued
    fe.on_branch_resolved(st, st.by_tag("I2"), True)
    assert st.timeline[-1].flushed and st.pc == 0
    assert fe.predictor.state(1) == 1


# ------------------------------------------------------- whole loop with P4
def test_loop_index_before_branch():
    """The evaluation shape: an integer loop-index update right before the only branch."""
    prog = [ins(0, Op.ADDI, "R1", "R0", imm=0),
            ins(1, Op.ADDI, "R2", "R0", imm=3),
            ins(2, Op.ADDI, "R1", "R1", imm=1),
            ins(3, Op.BNE, rs="R1", rt="R2", target=2),
            ins(4, Op.ADDI, "R3", "R0", imm=7)]
    st, fe = run(prog)
    assert (st.regs.get("R1"), st.regs.get("R3")) == (3, 7)
    # outcomes T, T, N: 11 -> 11 -> 11 -> 10
    assert fe.predictor.snapshot() == {3: "10 weakly taken"}
    done = [r for r in st.timeline if not r.flushed]
    assert [r.pc for r in done] == [0, 1, 2, 3, 2, 3, 2, 3, 4]
    assert all(r.write is not None for r in done)
    assert any(r.flushed for r in st.timeline)        # last guess was wrong -> flush
    assert all(r.exec_start is None for r in st.timeline if r.flushed)
    assert all(st.regs.qi(r) is None for r in st.regs.names())   # no tag left behind
    assert fe.pending == [] and fe.predicted_taken == {}


def test_no_value_lost_when_loop_index_is_slow():
    """Slow ADDI + enough INT stations: the wrong-path ADDI R1 issues before the real one
    broadcasts. Renaming the register file directly would lose R1's final value."""
    cfg = SimConfig(initial_int_regs={"R2": 3})
    cfg.latencies["ADDI"] = 3
    cfg.station_sizes[StationType.INT] = 4
    prog = [ins(0, Op.ADDI, "R1", "R1", imm=1),
            ins(1, Op.BNE, rs="R1", rt="R2", target=0)]
    st, fe = run(prog, cfg)
    assert st.regs.get("R1") == 3
    assert all(st.regs.qi(r) is None for r in st.regs.names())


def test_example_loop_matches_reference():
    """The program from the project PDF, end to end, against P1's reference interpreter."""
    prog = [ins(0, Op.ADDI, "R1", "R0", imm=0),
            ins(1, Op.ADDI, "R2", "R0", imm=32),
            ins(2, Op.L_D, "F0", "R1", imm=0),
            ins(3, Op.MUL_D, "F2", "F0", "F4"),
            ins(4, Op.ADD_D, "F2", "F2", "F6"),
            ins(5, Op.S_D, rs="R1", rt="F2", imm=0),
            ins(6, Op.ADDI, "R1", "R1", imm=8),
            ins(7, Op.BNE, rs="R1", rt="R2", target=2)]
    cfg = SimConfig(initial_fp_regs={"F4": 2.0, "F6": 1.0},
                    initial_memory={0: 1.5, 8: 2.5, 16: 3.0, 24: 4.0})
    st, fe = run(prog, cfg)
    ref = run_reference(prog, cfg)
    for name in st.regs.names():
        assert st.regs.get(name) == ref.registers.get(name), name
    assert fe.predictor.snapshot() == {7: "10 weakly taken"}
