"""Simulation tab: shows one Snapshot (one cycle).   OWNER: P6

Layout (fits a 1280x720 screen):
    left:  instruction timeline        right: int regs | FP regs | this cycle (CDB, predictor)
           stations (or pipeline)             data cache
                                              instruction queue
"""
import tkinter as tk
from tkinter import ttk

STATION_NAMES = {"FP_ADD": "FP add/sub", "FP_MUL": "FP mul/div", "INT": "Integer",
                 "LOAD": "Load buffers", "STORE": "Store buffers"}


def fmt(v):
    if v is None:
        return ""
    if isinstance(v, float):
        return f"{v:.4g}"
    return str(v)


def table(parent, title, columns, widths, height, tree=False):
    """A titled Treeview with a scrollbar. The frame is in t.box."""
    box = ttk.LabelFrame(parent, text=title, padding=2)
    t = ttk.Treeview(box, columns=columns, height=height, show="tree headings" if tree else "headings")
    if tree:
        t.column("#0", width=105, stretch=False)
    for col, w in zip(columns, widths):
        t.heading(col, text=col)
        t.column(col, width=w, minwidth=20, anchor="center",
                 stretch=col in ("Instruction", "Note", "Data", "Next to issue"))
    sb = ttk.Scrollbar(box, orient="vertical", command=t.yview)
    t.configure(yscrollcommand=sb.set)
    sb.pack(side="right", fill="y")
    t.pack(fill="both", expand=True)
    t.box = box
    t.tag_configure("flushed", foreground="#9a9a9a")
    t.tag_configure("busy", background="#fff2c2")
    t.tag_configure("changed", background="#cdeecd")
    t.tag_configure("waiting", foreground="#b25e00")
    return t


def fill(t, rows):
    """rows: list of (values, tags)."""
    t.delete(*t.get_children())
    for values, tags in rows:
        t.insert("", "end", values=values, tags=tags)


class SimView(ttk.Frame):
    def __init__(self, parent):
        super().__init__(parent, padding=4)
        left = ttk.Frame(self)
        left.pack(side="left", fill="both", expand=True)
        right = ttk.Frame(self)
        right.pack(side="left", fill="both", padx=(4, 0))

        # left column
        self.timeline = table(left, "Instructions  (green = wrote its result this cycle, grey = flushed)",
                              ("#", "Instruction", "Iter", "Issue", "Exec start", "Exec end", "Write", "Note"),
                              (30, 150, 35, 45, 65, 60, 45, 230), height=8)
        self.timeline.box.pack(fill="both", expand=True)
        self.stations = table(left, "Reservation stations and buffers  (yellow = busy)",
                              ("Tag", "Busy", "Op", "Vj", "Vk", "Qj", "Qk", "A", "Left", "Instruction"),
                              (40, 40, 55, 55, 55, 40, 40, 45, 35, 140), height=10, tree=True)
        self.pipeline = table(left, "Pipeline stages", ("Stage", "Instruction"), (70, 300), height=5)
        self.stations.box.pack(fill="both", expand=True, pady=(4, 0))

        # right column
        top = ttk.Frame(right)
        top.pack(fill="both", expand=True)
        self.int_regs = table(top, "Integer regs", ("Reg", "Value", "Qi"), (38, 60, 38), height=9)
        self.int_regs.box.pack(side="left", fill="y")
        self.fp_regs = table(top, "FP regs", ("Reg", "Value", "Qi"), (38, 60, 38), height=9)
        self.fp_regs.box.pack(side="left", fill="y", padx=4)
        info = ttk.LabelFrame(top, text="This cycle", padding=2)
        info.pack(side="left", fill="both", expand=True)
        self.info = tk.Text(info, width=24, height=8, font=("Consolas", 9), wrap="word")
        self.info.pack(fill="both", expand=True)

        self.cache = table(right, "Data cache", ("Line", "Valid", "Tag", "Block addr", "Used", "Data"),
                           (35, 40, 35, 65, 40, 250), height=4)
        self.cache.box.pack(fill="both", expand=True, pady=4)
        self.queue = table(right, "Instruction queue", ("Next to issue",), (300,), height=4)
        self.queue.box.pack(fill="both", expand=True)

    def show_mode(self, mode):
        """Tomasulo shows its stations; the pipeline shows its 5 stages instead."""
        self.stations.box.pack_forget()
        self.pipeline.box.pack_forget()
        box = self.pipeline.box if mode == "pipeline" else self.stations.box
        box.pack(fill="both", expand=True, pady=(4, 0))

    def render(self, snap, prev=None):
        fill(self.timeline, [
            ((r.seq, r.text, r.iteration, fmt(r.issue), fmt(r.exec_start), fmt(r.exec_end),
              fmt(r.write), ("FLUSHED  " if r.flushed else "") + r.note),
             ("flushed",) if r.flushed else ("changed",) if r.write == snap.cycle else ())
            for r in snap.timeline])
        if snap.timeline:
            self.timeline.see(self.timeline.get_children()[-1])

        self.stations.delete(*self.stations.get_children())
        for typ, rows in snap.stations.items():
            parent = self.stations.insert("", "end", text=STATION_NAMES.get(typ, typ), open=True)
            for s in rows:
                values = ((s.tag, "yes", s.op, fmt(s.vj), fmt(s.vk), fmt(s.qj), fmt(s.qk),
                           fmt(s.address), fmt(s.remaining), s.instruction) if s.busy else
                          (s.tag, "no") + ("",) * 8)
                self.stations.insert(parent, "end", values=values, tags=("busy",) if s.busy else ())

        fill(self.pipeline, [((stage, ins), ("busy",) if ins else ())
                             for stage, ins in snap.pipeline.items()])

        old = {r.name: r.value for r in prev.int_regs + prev.fp_regs} if prev else {}
        for t, regs in ((self.int_regs, snap.int_regs), (self.fp_regs, snap.fp_regs)):
            fill(t, [((r.name, fmt(r.value), fmt(r.qi)),
                      ("changed",) if r.name in old and old[r.name] != r.value else
                      ("waiting",) if r.qi else ())
                     for r in regs])

        fill(self.cache, [((i, "yes" if c.valid else "no", fmt(c.tag), fmt(c.block_start),
                            c.last_used if c.valid else "", c.data.hex(" ") if c.valid else ""),
                           ("busy",) if c.valid else ())
                          for i, c in enumerate(snap.cache)])
        self.cache.box.config(text=f"Data cache   hits: {snap.cache_hits}   misses: {snap.cache_misses}")
        fill(self.queue, [((q,), ()) for q in snap.queue])

        lines = ["CDB:"] + [f"  {c}" for c in snap.cdb] + (["  -"] if not snap.cdb else [])
        if snap.predictor:
            lines += ["", "Predictor (pc: bits):"] + [f"  {pc}: {b}" for pc, b in snap.predictor.items()]
        if snap.log:
            lines += [""] + snap.log
        self.info.delete("1.0", "end")
        self.info.insert("1.0", "\n".join(lines))
