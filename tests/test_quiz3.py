"""CSEN 702 Quiz 3 (V1 and V2): Tomasulo must give the model answer's summary table exactly.

V2 checks the address-clash rule: S.D 8(R5) after R5 = R5 - 8 has the same address as the
pending L.D 0(R5), so it may not issue until the cycle after the load writes back (11), and
DIV.D behind it issues in 12."""
import pytest

from sim.config import SimConfig
from sim.engine_api import create_engine, run_to_end
from sim.isa import StationType
from sim.parser import parse_file


def config(miss_penalty, r5):
    c = SimConfig(hit_latency=2, miss_penalty=miss_penalty, initial_int_regs={"R5": r5},
                  initial_memory={0: 1.5, 8: 2.5, 16: 3.5})
    c.latencies.update(FP_MUL=6, FP_DIV=6, FP_ADD=3, FP_SUB=3, ADDI=1)
    c.station_sizes = {t: 2 for t in StationType}
    return c


ANSWERS = {   # op -> (issue, exec start, exec end, write)
    "programs/quiz3_v1.asm": (config(4, 0), {
        "L.D": (1, 2, 7, 8), "MUL.D": (2, 9, 14, 15), "ADD.D": (3, 16, 18, 19),
        "SUB.D": (4, 5, 7, 9), "S.D": (5, 10, 11, 12)}),
    "programs/quiz3_v2.asm": (config(6, 16), {
        "L.D": (1, 2, 9, 10), "MUL.D": (3, 11, 16, 17), "ADD.D": (4, 18, 20, 21),
        "SUB.D": (5, 6, 8, 9), "S.D": (11, 12, 13, 14), "DIV.D": (12, 13, 18, 19)}),
}


@pytest.mark.parametrize("path", ANSWERS)
def test_quiz3_summary_table(path):
    cfg, answer = ANSWERS[path]
    history = run_to_end(create_engine("tomasulo", parse_file(path), cfg))
    got = {r.text.split()[0]: (r.issue, r.exec_start, r.exec_end, r.write)
           for r in history[-1].timeline}
    for op, expected in answer.items():
        assert got[op] == expected, op
