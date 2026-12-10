"""P5 - regular in-order pipeline. Uses FakeCache (fixed latency 2) so it doesn't need P2."""
from sim.config import SimConfig
from sim.engine_api import run_to_end
from sim.isa import Op
from sim.memory.memory import Memory
from sim.parser import parse_file
from sim.pipeline.engine import PipelineEngine
from sim.reference import run_reference
from sim.testing import FakeCache, ins

PROGRAMS = ["programs/example_loop.asm", "programs/hazards_no_loop.asm",
            "programs/address_clash.asm", "programs/raw_chain.asm",
            "programs/waw_war.asm", "programs/nested_branches.asm",
            "programs/cache_misses.asm", "programs/full_stations.asm"]


def run(prog, cfg=None, cache_latency=2):
    cfg = cfg or SimConfig()
    mem = Memory(cfg.memory_size, cfg.initial_memory)
    eng = PipelineEngine(prog, cfg, cache=FakeCache(mem, cache_latency))
    eng.memory = mem                      # so tests can read what the stores wrote
    return eng, run_to_end(eng)


def rows(history):
    return {r.seq: r for r in history[-1].timeline}


def test_raw_chain_final_values():
    eng, _ = run([ins(0, Op.ADDI, "R1", "R0", imm=5), ins(1, Op.ADDI, "R2", "R1", imm=1)])
    assert eng.regs.get("R2") == 6


def test_independent_instructions_flow_one_per_cycle():
    eng, h = run([ins(0, Op.ADDI, "R1", "R0", imm=1), ins(1, Op.ADDI, "R2", "R0", imm=2),
                  ins(2, Op.ADDI, "R3", "R0", imm=3)])
    r = rows(h)
    # IF 1, ID 2, EX 3, MEM 4, WB 5 - then one cycle apart
    assert [(r[i].issue, r[i].exec_start, r[i].write) for i in range(3)] == \
        [(2, 3, 5), (3, 4, 6), (4, 5, 7)]
    assert h[-1].cycle == 7


def test_alu_result_is_forwarded_next_cycle():
    _, h = run([ins(0, Op.ADDI, "R1", "R0", imm=5), ins(1, Op.ADDI, "R2", "R1", imm=1)])
    r = rows(h)
    assert r[0].exec_end == 3 and r[1].exec_start == 4     # no stall with forwarding


def test_load_use_waits_for_mem():
    cfg = SimConfig(initial_memory={0: 1.5})
    _, h = run([ins(0, Op.L_D, "F0", "R0", imm=0), ins(1, Op.ADD_D, "F2", "F0", "F0")],
               cfg, cache_latency=2)
    r = rows(h)
    # L.D: EX 3, MEM 4-5 -> ADD.D can enter EX at 6
    assert r[1].exec_start == 6


def test_ex_units_are_pipelined_but_leave_in_order():
    cfg = SimConfig()
    cfg.latencies["FP_MUL"] = 5
    _, h = run([ins(0, Op.MUL_D, "F0", "F2", "F4"), ins(1, Op.ADDI, "R1", "R0", imm=1)], cfg)
    r = rows(h)
    assert (r[0].exec_start, r[0].exec_end, r[0].write) == (3, 7, 9)
    assert (r[1].exec_start, r[1].exec_end) == (4, 4)      # enters EX while MUL.D is still there
    assert r[1].write == 10                                 # but leaves EX after it (in order)


def test_misprediction_flushes_and_fixes_pc():
    # predictor starts at 11 (taken) -> the last BNE is mispredicted
    prog = parse_file("programs/example_loop.asm")
    cfg = SimConfig(initial_fp_regs={"F4": 2.0, "F6": 1.0})
    eng, h = run(prog, cfg)
    flushed = [r for r in h[-1].timeline if r.flushed]
    assert flushed and all(r.write is None and r.exec_start is None for r in flushed)
    assert eng.regs.get("R1") == 32


def test_every_program_matches_reference():
    cfg = SimConfig(initial_fp_regs={"F4": 2.0, "F6": 1.0}, initial_int_regs={"R2": 16, "R3": 8},
                    initial_memory={i * 8: 1.5 + i for i in range(16)})
    for path in PROGRAMS:
        prog = parse_file(path)
        ref = run_reference(prog, cfg)
        eng, h = run(prog, cfg)
        for r in h[-1].int_regs + h[-1].fp_regs:
            assert r.value == ref.registers.get(r.name), (path, r.name)
        assert eng.memory.read(0, 512) == ref.memory.read(0, 512), path
