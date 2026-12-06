"""P1 - parser and reference interpreter."""
from sim.config import SimConfig
from sim.isa import Op
from sim.parser import parse_file, parse_program
from sim.reference import run_reference


def test_example_loop_parses():
    prog = parse_file("programs/example_loop.asm")
    assert len(prog) == 8
    ld = prog[2]
    assert (ld.op, ld.rd, ld.rs, ld.imm, ld.label) == (Op.L_D, "F0", "R1", 0, "LOOP")
    bne = prog[7]
    assert (bne.op, bne.rs, bne.rt, bne.target) == (Op.BNE, "R1", "R2", 2)


def test_store_fields():
    (sd,) = parse_program("s.d F2, 8(R1)")
    assert (sd.op, sd.rt, sd.rs, sd.imm, sd.rd) == (Op.S_D, "F2", "R1", 8, None)


def test_reference_runs_example_loop():
    res = run_reference(parse_file("programs/example_loop.asm"), SimConfig())
    assert res.registers.get("R1") == 32
    assert res.executed == 2 + 4 * 6
