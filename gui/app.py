"""Tkinter GUI.                                       OWNER: P6

What the PDF needs on screen:
  * load a .asm/.txt file with the program
  * BEFORE running: inputs for every SimConfig field - latency per type, size of every
    station/buffer, cache size, block size, hit latency, miss penalty, register values
    (and optionally memory values); choose mode Tomasulo / regular pipeline
  * step cycle by cycle (Next, Back, Run to end, Reset) showing for the current cycle:
      instruction timeline (issue / exec start-end / write), every reservation station
      and load/store buffer, both register files (value + Qi), the cache lines
      (+ hits/misses), the instruction queue, the CDB this cycle, predictor state, log

Talk to the simulator ONLY through sim.engine_api (create_engine / step / snapshot)
and read sim.snapshot.Snapshot. Keep a list of snapshots so Back is just an index.

This file is a bare starting point: a text dump of the Snapshot. Replace it with real
tables (ttk.Treeview works well) and a config form.
"""
from __future__ import annotations

import tkinter as tk
from dataclasses import asdict
from pprint import pformat

from sim.snapshot import Snapshot


class App(tk.Tk):
    def __init__(self, engine) -> None:
        super().__init__()
        self.title("Tomasulo Simulator")
        self.geometry("1000x700")
        self.engine = engine
        self.history: list[Snapshot] = [engine.snapshot()]
        self.index = 0

        bar = tk.Frame(self)
        bar.pack(fill="x")
        tk.Button(bar, text="< Back", command=self.back).pack(side="left")
        tk.Button(bar, text="Next >", command=self.next).pack(side="left")
        self.label = tk.Label(bar)
        self.label.pack(side="left", padx=10)
        self.text = tk.Text(self, font=("Consolas", 10))
        self.text.pack(fill="both", expand=True)
        self.render()

    def next(self) -> None:
        if self.index == len(self.history) - 1 and not self.engine.is_done():
            self.history.append(self.engine.step())
        self.index = min(self.index + 1, len(self.history) - 1)
        self.render()

    def back(self) -> None:
        self.index = max(self.index - 1, 0)
        self.render()

    def render(self) -> None:
        snap = self.history[self.index]
        self.label.config(text=f"cycle {snap.cycle}{'  (done)' if snap.done else ''}")
        self.text.delete("1.0", "end")
        self.text.insert("end", pformat(asdict(snap), width=120, sort_dicts=False))


def run(engine) -> None:
    App(engine).mainloop()
