"""2-bit saturating branch predictor.                 OWNER: P3

States (the 2 prediction bits):
    0 = 00 strongly not taken      1 = 01 weakly not taken
    2 = 10 weakly taken            3 = 11 strongly taken
Predict taken when the state is 10 or 11 (state >= 2).

Update with the ACTUAL outcome (standard state diagram):
    taken      -> move one step up   (00 -> 01 -> 10 -> 11, stays at 11)
    not taken  -> move one step down (11 -> 10 -> 01 -> 00, stays at 00)
So one wrong guess in a "strong" state only weakens it; it takes two in a row to flip it.

Initial state: 11 (strongly taken), as the project clarifications require.

No Pattern History Table: the evaluation code has a single branch, so in practice there is
one counter. We still keep the counter per branch pc in a small dict, so a program with two
branches (programs/nested_branches.asm) doesn't mix the two branches' histories, and the GUI
can show "pc -> bits".
"""
from __future__ import annotations

STRONGLY_NOT_TAKEN, WEAKLY_NOT_TAKEN, WEAKLY_TAKEN, STRONGLY_TAKEN = 0, 1, 2, 3

STATE_NAMES: dict[int, str] = {
    STRONGLY_NOT_TAKEN: "strongly not taken",
    WEAKLY_NOT_TAKEN: "weakly not taken",
    WEAKLY_TAKEN: "weakly taken",
    STRONGLY_TAKEN: "strongly taken",
}


class TwoBitPredictor:
    def __init__(self, initial_state: int = STRONGLY_TAKEN) -> None:
        if initial_state not in STATE_NAMES:
            raise ValueError(f"predictor state must be 0..3, got {initial_state}")
        self.initial_state = initial_state
        self.table: dict[int, int] = {}   # branch pc -> current 2-bit state

    def state(self, pc: int) -> int:
        """Current 2-bit state of the branch at `pc` (initial state if never seen)."""
        return self.table.get(pc, self.initial_state)

    def predict(self, pc: int) -> bool:
        """True = predict taken. Also registers the branch so the GUI shows its bits."""
        self.table.setdefault(pc, self.initial_state)
        return self.state(pc) >= WEAKLY_TAKEN

    def update(self, pc: int, taken: bool) -> None:
        """Move the counter one step toward the actual outcome, saturating at 00 and 11."""
        current = self.state(pc)
        if taken:
            self.table[pc] = min(current + 1, STRONGLY_TAKEN)
        else:
            self.table[pc] = max(current - 1, STRONGLY_NOT_TAKEN)

    def snapshot(self) -> dict[int, str]:
        """pc -> readable state, e.g. {7: '10 weakly taken'}"""
        return {pc: f"{s:02b} {STATE_NAMES[s]}" for pc, s in sorted(self.table.items())}
