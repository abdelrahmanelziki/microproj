"""Main window: Setup tab + Simulation tab with Back / Next / Run / Reset.   OWNER: P6

Talks to the simulator only through sim.engine_api and reads sim.snapshot.Snapshot.
Every cycle's Snapshot is kept in self.history, so Back is just an index.
"""
import tkinter as tk
from tkinter import messagebox, ttk

from gui.setup_panel import SetupPanel
from gui.sim_view import SimView
from sim.engine_api import create_engine
from sim.parser import ParseError, parse_program

MAX_CYCLES = 20000


class App(tk.Tk):
    def __init__(self, engine=None):
        super().__init__()
        self.title("Tomasulo Simulator")
        self.geometry("1280x700")
        self.minsize(1100, 600)
        try:
            self.state("zoomed")                       # maximized on Windows
        except tk.TclError:
            pass
        ttk.Style(self).theme_use("clam")
        self.engine, self.history, self.index, self.mode = None, [], 0, "tomasulo"

        self.tabs = ttk.Notebook(self)
        self.tabs.pack(fill="both", expand=True)
        self.setup = SetupPanel(self.tabs, self.start)
        self.tabs.add(self.setup, text="  Setup  ")
        sim = ttk.Frame(self.tabs)
        self.tabs.add(sim, text="  Simulation  ")

        bar = ttk.Frame(sim, padding=(6, 6, 6, 0))
        bar.pack(fill="x")
        for text, cmd in [("⟲ Reset", self.reset), ("◀ Back", self.back),
                          ("Next ▶", self.next), ("Run to end ⏭", self.run_to_end)]:
            ttk.Button(bar, text=text, command=cmd).pack(side="left", padx=2)
        self.cycle_label = ttk.Label(bar, font=("Segoe UI", 13, "bold"))
        self.cycle_label.pack(side="left", padx=16)
        ttk.Label(bar, text="keyboard: ← back   → next").pack(side="right")
        self.view = SimView(sim)
        self.view.pack(fill="both", expand=True)

        self.bind("<Right>", lambda e: self.next())
        self.bind("<Left>", lambda e: self.back())
        if engine is not None:                         # e.g. the fake engine
            self.load_engine(engine, "tomasulo")

    def start(self, source, mode):
        try:
            program = parse_program(source)
            if not program:
                raise ValueError("The program is empty")
            config = self.setup.read_config()
        except (ParseError, ValueError) as err:
            messagebox.showerror("Can't start", str(err))
            return
        self.program, self.config = program, config
        self.load_engine(create_engine(mode, program, config), mode)

    def load_engine(self, engine, mode):
        self.engine, self.mode = engine, mode
        self.history, self.index = [engine.snapshot()], 0
        self.view.show_mode(mode)
        self.tabs.select(1)
        self.render()

    def reset(self):
        if self.engine is not None and hasattr(self, "program"):
            self.load_engine(create_engine(self.mode, self.program, self.config), self.mode)

    def next(self):
        if self.engine is None:
            return
        if self.index == len(self.history) - 1:
            if self.engine.is_done():
                return
            try:
                self.history.append(self.engine.step())
            except Exception as err:                   # show simulator errors instead of freezing
                messagebox.showerror("Simulation error", f"{type(err).__name__}: {err}")
                return
        self.index += 1
        self.render()

    def back(self):
        if self.index > 0:
            self.index -= 1
            self.render()

    def run_to_end(self):
        while self.engine is not None and not self.history[-1].done and len(self.history) < MAX_CYCLES:
            self.index = len(self.history) - 1
            before = len(self.history)
            self.next()
            if len(self.history) == before:            # error shown, stop
                break
        self.index = len(self.history) - 1
        self.render()

    def render(self):
        snap = self.history[self.index]
        prev = self.history[self.index - 1] if self.index > 0 else None
        mode = "Tomasulo" if self.mode == "tomasulo" else "Regular pipeline"
        self.cycle_label.config(text=f"{mode}  —  cycle {snap.cycle}" + ("   ✔ finished" if snap.done else ""))
        self.view.render(snap, prev)


def run(engine=None):
    App(engine).mainloop()
