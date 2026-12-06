"""Integer and floating-point register files with Tomasulo tags (Qi).

SHARED, already implemented. R0 is hard-wired to 0.
"""
from __future__ import annotations

from dataclasses import dataclass

from sim.snapshot import RegisterView

NUM_REGS = 32


@dataclass
class _Reg:
    value: int | float
    qi: str | None = None   # tag of the station that will produce this register, or None


class RegisterFile:
    def __init__(self, init_int: dict[str, int] | None = None,
                 init_fp: dict[str, float] | None = None) -> None:
        self._regs: dict[str, _Reg] = {}
        for i in range(NUM_REGS):
            self._regs[f"R{i}"] = _Reg(0)
            self._regs[f"F{i}"] = _Reg(0.0)
        for name, v in (init_int or {}).items():
            self.set(name, int(v))
        for name, v in (init_fp or {}).items():
            self.set(name, float(v))

    def _get(self, name: str) -> _Reg:
        try:
            return self._regs[name.upper()]
        except KeyError:
            raise KeyError(f"unknown register {name!r}") from None

    # --- values ---
    def get(self, name: str) -> int | float:
        return self._get(name).value

    def set(self, name: str, value: int | float) -> None:
        if name.upper() == "R0":
            return  # R0 is always 0
        reg = self._get(name)
        reg.value = float(value) if name.upper().startswith("F") else int(value)

    # --- Tomasulo tags ---
    def qi(self, name: str) -> str | None:
        return None if name.upper() == "R0" else self._get(name).qi

    def set_qi(self, name: str, tag: str | None) -> None:
        if name.upper() != "R0":
            self._get(name).qi = tag

    def names(self) -> list[str]:
        return list(self._regs)

    def snapshot(self, prefix: str) -> list[RegisterView]:
        """prefix 'R' -> integer file, 'F' -> FP file."""
        return [RegisterView(n, r.value, r.qi) for n, r in self._regs.items() if n.startswith(prefix)]
