"""GUI checks (P6): the Setup form becomes the right SimConfig, and stepping works.
Skipped when there is no display (tkinter cannot open a window)."""
import tkinter as tk
from pathlib import Path

import pytest

from sim.isa import StationType

from gui import app as gui_app


@pytest.fixture(scope="module")
def app():
    """One window for the whole file (Tk on Windows can fail to start twice in one run)."""
    try:
        a = gui_app.App()
    except tk.TclError:
        pytest.skip("no display")
    a.withdraw()
    a.errors = []
    real = gui_app.messagebox.showerror
    gui_app.messagebox.showerror = lambda title, msg: a.errors.append(msg)
    yield a
    gui_app.messagebox.showerror = real
    a.destroy()


def set_program(app, text):
    app.setup.program.delete("1.0", "end")
    app.setup.program.insert("1.0", text)


def test_form_values_reach_the_config(app):
    app.setup.vars["lat", "FP_MUL"].set("6")
    app.setup.vars["size", StationType.FP_MUL].set("1")     # same name, different section
    app.setup.vars["cache", "block_size"].set("8")
    app.setup.regs.delete("1.0", "end")
    app.setup.regs.insert("1.0", "R5 = 16, F4 = 2.5")
    cfg = app.setup.read_config()
    assert cfg.latencies["FP_MUL"] == 6 and cfg.station_sizes[StationType.FP_MUL] == 1
    assert cfg.block_size == 8
    assert cfg.initial_int_regs == {"R5": 16} and cfg.initial_fp_regs == {"F4": 2.5}


@pytest.mark.parametrize("mode,cycles", [("tomasulo", 22), ("pipeline", 26)])
def test_practice7_runs_in_the_gui(app, mode, cycles):
    set_program(app, Path("programs/practice7_question.asm").read_text())
    app.setup.vars["lat", "FP_MUL"].set("6")
    app.setup.vars["lat", "FP_ADD"].set("4")
    app.setup.vars["size", StationType.FP_MUL].set("2")
    app.setup.vars["cache", "block_size"].set("16")
    app.errors.clear()
    app.setup.mode.set(mode)
    app.setup.start()
    app.next(); app.next(); app.back()
    assert app.history[app.index].cycle == 1                # Back shows the earlier cycle again
    app.run_to_end()
    assert app.history[-1].done and app.history[-1].cycle == cycles
    assert not app.errors


def test_bad_input_shows_a_message_instead_of_crashing(app):
    app.errors.clear()
    before = app.engine
    set_program(app, "FOO R1, R2")
    app.setup.start()
    app.setup.vars["cache", "block_size"].set("abc")
    app.setup.start()
    assert len(app.errors) == 2 and app.engine is before   # nothing started
