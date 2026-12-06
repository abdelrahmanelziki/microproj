"""2-bit saturating branch predictor.                 OWNER: P3

States per branch pc: 0 strongly not taken, 1 weakly not taken,
                      2 weakly taken,       3 strongly taken.
Predict taken when state >= 2. Pick and document the initial state.
"""
from __future__ import annotations


class TwoBitPredictor:
    def __init__(self, initial_state: int = 1) -> None:
        self.initial_state = initial_state
        self.table: dict[int, int] = {}

    def predict(self, pc: int) -> bool:
        raise NotImplementedError("P3: predictor")

    def update(self, pc: int, taken: bool) -> None:
        raise NotImplementedError("P3: predictor")

    def snapshot(self) -> dict[int, str]:
        """pc -> readable state, e.g. {7: '10 weakly taken'}"""
        raise NotImplementedError("P3: predictor")
