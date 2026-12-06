"""P1 - parser and reference interpreter."""
import pytest

from sim.config import SimConfig
from sim.isa import Op, decode
from sim.parser import ParseError, parse_file, parse_program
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


def test_parser_handles_inline_label_comments_and_signed_operands():
    (instruction,) = parse_program("again: ADDI r1, r0, #-8 // initialize")
    assert (instruction.label, instruction.rd, instruction.imm) == ("again", "R1", -8)

    (load,) = parse_program("L.D F2, -8(R1)")
    assert (load.rd, load.rs, load.imm) == ("F2", "R1", -8)

    (load_zero,) = parse_program("L.D F2, (R1)")
    assert load_zero.imm == 0


@pytest.mark.parametrize("source", [
    "ADDI R32, R0, #1",
    "ADDI R1, R0, nope",
    "L.D F0, 4(F1)",
    "BNE R1, R2, MISSING",
    "ADD.D F0, F1",
])
def test_parser_reports_invalid_source_with_line_number(source):
    with pytest.raises(ParseError) as error:
        parse_program(source)
    assert error.value.line_no == 1


@pytest.mark.parametrize("offset", ["+(R1)", "-(R1)"])
def test_parser_rejects_sign_without_memory_offset_digits(offset):
    with pytest.raises(ParseError) as error:
        parse_program(f"ADDI R1, R0, #0\nL.D F0, {offset}")
    assert error.value.line_no == 2


def test_reference_loads_stores_and_branches():
    program = parse_program("""
        ADDI R1, R0, #0
        ADDI R2, R0, #3
    loop: ADDI R1, R1, #1
        BNE R1, R2, loop
        S.D F4, 8(R0)
        L.D F6, 8(R0)
    """)
    result = run_reference(
        program,
        SimConfig(initial_fp_regs={"F4": 7.25}),
    )
    assert result.registers.get("R1") == 3
    assert result.registers.get("F6") == 7.25
    assert result.executed == 10


def test_reference_raw_dependencies_produce_expected_values():
    program = parse_program("""
        ADDI R1, R0, #5
        ADDI R2, R1, #3
        ADDI R3, R2, #4
        ADD.D F2, F4, F6
        MUL.D F8, F2, F4
    """)
    result = run_reference(
        program, SimConfig(initial_fp_regs={"F4": 2.0, "F6": 3.0})
    )
    assert result.registers.get("R3") == 12
    assert result.registers.get("F2") == 5.0
    assert result.registers.get("F8") == 10.0


def test_reference_war_preserves_earlier_source_value():
    program = parse_program("""
        ADD.D F8, F4, F6
        ADD.D F4, F2, F6
        ADD.D F10, F4, F8
    """)
    result = run_reference(
        program,
        SimConfig(initial_fp_regs={"F2": 10.0, "F4": 2.0, "F6": 3.0}),
    )
    assert result.registers.get("F8") == 5.0
    assert result.registers.get("F4") == 13.0
    assert result.registers.get("F10") == 18.0


def test_reference_waw_keeps_the_last_destination_value():
    program = parse_program("""
        ADD.D F4, F2, F6
        MUL.D F4, F4, F6
    """)
    result = run_reference(
        program, SimConfig(initial_fp_regs={"F2": 10.0, "F6": 3.0})
    )
    assert result.registers.get("F4") == 39.0


def test_reference_integer_load_and_store_values():
    program = parse_program("""
        ADDI R1, R0, #40
        ADDI R2, R0, #27
        SW R2, 0(R1)
        LW R3, 0(R1)
    """)
    result = run_reference(program, SimConfig())
    assert result.registers.get("R3") == 27
    assert decode(Op.LW, result.memory.read(40, 4)) == 27


def test_reference_floating_point_arithmetic_values():
    program = parse_program("""
        ADD.D F0, F4, F6
        SUB.D F2, F4, F6
        MUL.D F8, F4, F6
        DIV.D F10, F4, F6
    """)
    result = run_reference(
        program, SimConfig(initial_fp_regs={"F4": 6.0, "F6": 2.0})
    )
    assert result.registers.get("F0") == 8.0
    assert result.registers.get("F2") == 4.0
    assert result.registers.get("F8") == 12.0
    assert result.registers.get("F10") == 3.0


def test_reference_address_clash_forwards_stored_value_to_later_load():
    result = run_reference(
        parse_file("programs/address_clash.asm"),
        SimConfig(initial_fp_regs={"F4": 2.0, "F6": 1.0}),
    )
    assert result.registers.get("F2") == 3.0
    assert result.registers.get("F8") == 3.0
    assert decode(Op.L_D, result.memory.read(16, 8)) == 3.0
    assert decode(Op.L_D, result.memory.read(24, 8)) == 3.0


def test_nested_branch_program_is_an_additional_stress_case():
    # The official evaluation requires only one branch instruction.
    result = run_reference(
        parse_file("programs/nested_branches.asm"), SimConfig()
    )
    assert result.registers.get("R1") == 2
    assert result.registers.get("R4") == 3
    assert result.executed == 21


def test_reference_stops_infinite_loops_at_max_steps():
    program = parse_program("again: BNE R0, R1, again")
    with pytest.raises(RuntimeError, match="max_steps=4"):
        run_reference(program, SimConfig(initial_int_regs={"R1": 1}), max_steps=4)


def test_all_sample_programs_parse_and_reference_run():
    from pathlib import Path

    paths = sorted(Path("programs").glob("*.asm"))
    assert len(paths) >= 8
    config = SimConfig(
        initial_fp_regs={"F4": 2.0, "F6": 1.0},
        initial_int_regs={"R2": 1, "R3": 2},
        initial_memory={address: float(address // 8 + 1) for address in range(0, 128, 8)},
    )
    for path in paths:
        result = run_reference(parse_file(path), config)
        assert result.executed > 0, path.name
