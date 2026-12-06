"""Shared contracts (already implemented)."""
from sim.alu import branch_taken, compute
from sim.isa import Op, decode, encode
from sim.memory.memory import Memory
from sim.registers import RegisterFile
from sim.testing import ins, make_state


def test_r0_is_always_zero():
    regs = RegisterFile({"R0": 5})
    regs.set("R0", 7)
    regs.set_qi("R0", "I1")
    assert regs.get("R0") == 0 and regs.qi("R0") is None


def test_encode_decode_roundtrip():
    for op, v in [(Op.SD, -3), (Op.SW, 9), (Op.S_D, 2.5), (Op.S_S, 1.5)]:
        load = {Op.SD: Op.LD, Op.SW: Op.LW, Op.S_D: Op.L_D, Op.S_S: Op.L_S}[op]
        assert decode(load, encode(op, v)) == v


def test_memory_preload_doubles():
    m = Memory(64, {8: 3.25})
    assert decode(Op.L_D, m.read(8, 8)) == 3.25


def test_alu():
    assert compute(Op.ADDI, 4, imm=8) == 12
    assert compute(Op.MUL_D, 2.0, 3.0) == 6.0
    assert branch_taken(Op.BNE, 1, 2) and not branch_taken(Op.BEQ, 1, 2)


def test_state_has_tagged_stations():
    st = make_state([ins(0, Op.ADDI, "R1", "R0", imm=1)])
    assert [e.tag for e in st.stations[next(iter(st.stations))]][0] == "A1"
    assert st.free_entry(st.program[0].station_type).tag == "I1"
