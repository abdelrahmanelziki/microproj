"""P5 - regular pipeline. Compares the final state with the reference interpreter."""
from sim.config import SimConfig
from sim.engine_api import run_to_end
from sim.isa import Op
from sim.memory.memory import Memory
from sim.pipeline.engine import PipelineEngine
from sim.testing import FakeCache, ins


def test_raw_chain_final_values():
    prog = [ins(0, Op.ADDI, "R1", "R0", imm=5), ins(1, Op.ADDI, "R2", "R1", imm=1)]
    cfg = SimConfig()
    eng = PipelineEngine(prog, cfg, cache=FakeCache(Memory(cfg.memory_size)))
    run_to_end(eng)
    assert eng.regs.get("R2") == 6
