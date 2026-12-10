"""Whole simulator vs. the reference interpreter. Goes green once P1-P5 are in."""
import pytest

from sim.config import SimConfig
from sim.engine_api import create_engine, run_to_end
from sim.parser import parse_file
from sim.reference import run_reference

PROGRAMS = ["programs/example_loop.asm", "programs/hazards_no_loop.asm",
            "programs/address_clash.asm", "programs/raw_chain.asm",
            "programs/waw_war.asm", "programs/nested_branches.asm",
            "programs/cache_misses.asm", "programs/full_stations.asm",
            "programs/practice7_question.asm"]


@pytest.mark.parametrize("mode", ["tomasulo", "pipeline"])
@pytest.mark.parametrize("path", PROGRAMS)
def test_matches_reference(path, mode):
    cfg = SimConfig(initial_fp_regs={"F4": 2.0, "F6": 1.0}, initial_memory={0: 1.5, 8: 2.5})
    prog = parse_file(path)
    ref = run_reference(prog, cfg)
    final = run_to_end(create_engine(mode, prog, cfg))[-1]
    for r in final.int_regs + final.fp_regs:
        assert r.value == ref.registers.get(r.name), r.name
