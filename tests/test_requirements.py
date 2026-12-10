"""One test per requirement in the project PDF (good list of test cases for the report)."""
import pytest

from sim.config import SimConfig
from sim.engine_api import create_engine, run_to_end
from sim.isa import StationType
from sim.parser import parse_file, parse_program
from sim.reference import run_reference

MODES = ("tomasulo", "pipeline")


def cfg(**kw):
    return SimConfig(initial_fp_regs={"F4": 2.0, "F6": 1.5},
                     initial_memory={0: 1.5, 8: 2.5}, **kw)


def run(mode, program, config):
    return run_to_end(create_engine(mode, program, config))


def regs(snapshot):
    return {r.name: r.value for r in snapshot.int_regs + snapshot.fp_regs}


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize("hit,miss,size,block,stations,cdb",
                         [(1, 0, 256, 16, 3, 1), (3, 12, 32, 8, 1, 1), (2, 5, 64, 16, 2, 2)])
def test_every_instruction_gives_correct_results(mode, hit, miss, size, block, stations, cdb):
    """FP add/sub/mul/div (.D and .S), ADDI, SUBI, LW/LD/L.S/L.D, SW/SD/S.S/S.D, BNE, BEQ."""
    prog = parse_file("programs/all_instructions.asm")
    c = cfg(hit_latency=hit, miss_penalty=miss, cache_size=size, block_size=block, cdb_count=cdb)
    c.station_sizes = {t: stations for t in StationType}
    final = regs(run(mode, prog, c)[-1])
    expected = run_reference(prog, c).registers
    assert all(final[name] == expected.get(name) for name in final)


def test_user_latencies_are_used():
    c = cfg()
    c.latencies.update(FP_ADD=3, FP_SUB=4, FP_MUL=7, FP_DIV=9)
    prog = parse_program("ADD.D F0, F4, F6\nSUB.D F2, F4, F6\nMUL.D F8, F4, F6\nDIV.D F10, F4, F6")
    t = run("tomasulo", prog, c)[-1].timeline
    assert [r.exec_end - r.exec_start + 1 for r in t] == [3, 4, 7, 9]


def test_station_size_is_used():
    c = cfg()
    c.station_sizes[StationType.FP_MUL] = 1
    t = run("tomasulo", parse_program("MUL.D F0, F4, F6\nMUL.D F2, F4, F6"), c)[-1].timeline
    assert t[1].issue == t[0].write + 1          # waits for the only station to be freed


def test_cache_hit_miss_block_and_cache_size():
    prog = parse_program("L.D F0, 0(R0)\nL.D F2, 8(R0)\nL.D F4, 16(R0)\nL.D F6, 0(R0)")

    def loads(size, block):
        s = run("tomasulo", prog, SimConfig(cache_size=size, block_size=block,
                                            hit_latency=2, miss_penalty=10))[-1]
        return [r.exec_end - r.exec_start + 1 for r in s.timeline], s.cache_misses

    assert loads(256, 16) == ([12, 2, 12, 2], 2)  # empty at start; miss = hit + penalty
    assert loads(256, 8)[1] == 3                  # smaller blocks -> more misses
    assert loads(16, 8)[1] == 4                   # only 2 lines: block 0 is evicted (LRU)


def test_byte_addressing_access_can_span_two_blocks():
    s = run("tomasulo", parse_program("L.D F0, 4(R0)"),
            SimConfig(cache_size=256, block_size=8))[-1]
    assert sorted(l.block_start for l in s.cache if l.valid) == [0, 8]


@pytest.mark.parametrize("mode", MODES)
def test_address_clash(mode):
    prog = parse_program("MUL.D F2, F4, F6\nS.D F2, 0(R0)\nL.D F8, 0(R0)\n"
                         "S.D F4, 0(R0)\nL.D F10, 0(R0)")
    final = regs(run(mode, prog, cfg())[-1])
    assert (final["F8"], final["F10"]) == (3.0, 2.0)


def test_cdb_conflict_oldest_first():
    c = cfg()
    c.latencies.update(FP_ADD=3, FP_MUL=2)
    t = run("tomasulo", parse_program("ADD.D F0, F4, F6\nMUL.D F2, F4, F6"), c)[-1].timeline
    assert t[0].exec_end == t[1].exec_end         # both finish together
    assert (t[0].write, t[1].write) == (t[0].exec_end + 1, t[0].exec_end + 2)


@pytest.mark.parametrize("mode", MODES)
def test_wrong_prediction_is_flushed(mode):
    prog = parse_program("ADDI R1, R0, #1\nBEQ R1, R0, END\nADDI R2, R0, #5\nEND: ADDI R3, R0, #7")
    s = run(mode, prog, cfg())[-1]
    assert (regs(s)["R2"], regs(s)["R3"]) == (5, 7)
    assert any(r.flushed for r in s.timeline)     # predicted taken (11), was not taken


def test_regular_pipeline_starts_in_order():
    s = run("pipeline", parse_file("programs/hazards_no_loop.asm"), cfg())[-1]
    starts = [r.exec_start for r in s.timeline if r.exec_start and not r.flushed]
    assert starts == sorted(starts)


def test_lecture_1_2_3_instruction_format():
    """Examples written exactly as in Lectures 1-2-3 (textbook Figures A.23-A.25)."""
    prog = parse_program("LD R1,30(R2)\nLW R1,60(R2)\nL.S F0,50(R3)\nL.D F0,50(R2)\n"
                         "SD R3,500(R4)\nSW R3,500(R4)\nS.S F0,40(R3)\nS.D F0,40(R3)\n"
                         "ADDI R1,R2,#3\nSUBI R1,R1,#8\nname: BNE R3,R4,name")
    ld, sd, addi, bne = prog[0], prog[4], prog[8], prog[10]
    assert (ld.rd, ld.rs, ld.imm) == ("R1", "R2", 30)
    assert (sd.rt, sd.rs, sd.imm) == ("R3", "R4", 500)
    assert (addi.rd, addi.rs, addi.imm) == ("R1", "R2", 3)
    assert (bne.rs, bne.rt, bne.target) == ("R3", "R4", 10)
