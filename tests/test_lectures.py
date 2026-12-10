"""Lecture 11/12 (Tomasulo) Example 1: Tomasulo must give the slides' table exactly."""
from sim.config import SimConfig
from sim.engine_api import create_engine, run_to_end
from sim.isa import StationType
from sim.parser import parse_file


def test_lecture_example1_table():
    cfg = SimConfig(hit_latency=2, miss_penalty=0, initial_int_regs={"R2": 0, "R3": 8},
                    initial_memory={32: 1.5, 52: 2.5}, initial_fp_regs={"F4": 2.0})
    cfg.latencies.update(FP_ADD=2, FP_SUB=2, FP_MUL=10, FP_DIV=40)
    cfg.station_sizes.update({StationType.LOAD: 3, StationType.FP_ADD: 3, StationType.FP_MUL: 2})
    history = run_to_end(create_engine("tomasulo", parse_file("programs/lecture_example1.asm"), cfg))
    got = [(r.issue, r.exec_start, r.exec_end, r.write) for r in history[-1].timeline]
    assert got == [(1, 2, 3, 4), (2, 3, 4, 5), (3, 6, 15, 16),
                   (4, 6, 7, 8), (5, 17, 56, 57), (6, 9, 10, 11)]
