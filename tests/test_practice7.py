"""Practice Assignment 7 (CSEN 702): both engines must match the model answer cycle by cycle.
Integer MUL/ADD are written as MUL.D/ADD.D (same timing): MUL 6 cycles, ADD 4, 3 add + 2 mul stations."""
import pytest

from sim.config import SimConfig
from sim.engine_api import create_engine, run_to_end
from sim.isa import StationType
from sim.parser import parse_file

# (issue, exec start, exec end, write) per instruction, from the model answer
ANSWER = {
    "tomasulo": [(1, 2, 7, 8), (2, 9, 12, 13), (3, 4, 7, 9), (4, 5, 8, 10), (5, 11, 16, 17),
                 (10, 18, 21, 22)],
    # pipeline: issue = ID cycle, write = WB cycle
    "pipeline": [(2, 3, 8, 10), (3, 9, 12, 14), (9, 10, 13, 15), (10, 11, 14, 16),
                 (11, 15, 20, 22), (15, 21, 24, 26)],
}


@pytest.mark.parametrize("mode,total", [("tomasulo", 22), ("pipeline", 26)])
def test_matches_model_answer(mode, total):
    cfg = SimConfig()
    cfg.latencies.update(FP_MUL=6, FP_ADD=4)
    cfg.station_sizes.update({StationType.FP_ADD: 3, StationType.FP_MUL: 2})
    history = run_to_end(create_engine(mode, parse_file("programs/practice7_question.asm"), cfg))
    rows = [(r.issue, r.exec_start, r.exec_end, r.write) for r in history[-1].timeline]
    assert rows == ANSWER[mode]
    assert history[-1].cycle == total
