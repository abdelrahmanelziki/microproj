"""A fake engine that produces made-up Snapshots, so the GUI can be built
before the real engines work. SHARED. Switch with `python main.py --fake`."""
from __future__ import annotations

from sim.snapshot import (CacheLineView, RegisterView, Snapshot, StationView,
                          TimelineRow)

_PROGRAM = ["L.D F0, 0(R1)", "MUL.D F2, F0, F4", "ADD.D F2, F2, F6", "S.D F2, 0(R1)"]


class FakeEngine:
    def __init__(self, cycles: int = 6) -> None:
        self.cycle = 0
        self.cycles = cycles

    def is_done(self) -> bool:
        return self.cycle >= self.cycles

    def step(self) -> Snapshot:
        if not self.is_done():
            self.cycle += 1
        return self.snapshot()

    def snapshot(self) -> Snapshot:
        c = self.cycle
        rows = [TimelineRow(seq=i, pc=i, text=t, issue=i + 1,
                            exec_start=i + 2 if c >= i + 2 else None)
                for i, t in enumerate(_PROGRAM) if c >= i + 1]
        return Snapshot(
            cycle=c,
            done=self.is_done(),
            timeline=rows,
            stations={
                "FP_ADD": [StationView("A1", c >= 3, "ADD.D", qj="M1", vk=1.5,
                                       instruction=_PROGRAM[2]), StationView("A2", False)],
                "FP_MUL": [StationView("M1", c >= 2, "MUL.D", qj="L1", vk=2.0, remaining=4,
                                       instruction=_PROGRAM[1])],
                "INT": [StationView("I1", False)],
                "LOAD": [StationView("L1", c >= 1, "L.D", vj=0, address=0, remaining=2,
                                     instruction=_PROGRAM[0])],
                "STORE": [StationView("S1", c >= 4, "S.D", vj=0, qk="A1", address=0,
                                      instruction=_PROGRAM[3])],
            },
            int_regs=[RegisterView(f"R{i}", i * 8) for i in range(32)],
            fp_regs=[RegisterView(f"F{i}", float(i), "M1" if i == 2 and c >= 2 else None)
                     for i in range(32)],
            cache=[CacheLineView(True, 0, 0, bytes(16), c), CacheLineView(False, None, None)],
            cache_hits=c // 2,
            cache_misses=1,
            queue=_PROGRAM[c:],
            cdb=[f"L1 -> 3.0"] if c == 4 else [],
            predictor={7: "01 weakly not taken"},
            log=[f"fake cycle {c}"],
        )
