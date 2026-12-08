"""Setup tab: program, mode and every user setting -> (program text, mode, SimConfig).   OWNER: P6"""
import re
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, ttk

from sim.config import SimConfig
from sim.isa import StationType

LATENCIES = [("FP_ADD", "ADD.D / ADD.S"), ("FP_SUB", "SUB.D / SUB.S"), ("FP_MUL", "MUL.D / MUL.S"),
             ("FP_DIV", "DIV.D / DIV.S"), ("ADDI", "ADDI"), ("SUBI", "SUBI"), ("BRANCH", "BNE / BEQ")]
STATIONS = [(StationType.FP_ADD, "FP add/sub stations"), (StationType.FP_MUL, "FP mul/div stations"),
            (StationType.INT, "Integer stations"), (StationType.LOAD, "Load buffers"),
            (StationType.STORE, "Store buffers")]
CACHE = [("cache_size", "Cache size (bytes)"), ("block_size", "Block size (bytes)"),
         ("hit_latency", "Hit latency (cycles)"), ("miss_penalty", "Miss penalty (cycles)"),
         ("cdb_count", "Results on CDB per cycle")]

DEFAULT_PROGRAM = Path(__file__).resolve().parents[1] / "programs" / "example_loop.asm"
DEFAULT_REGS = "F4 = 2.0\nF6 = 1.5"
DEFAULT_MEMORY = "0 = 1.5\n8 = 2.5\n16 = 3.5\n24 = 4.5"


class SetupPanel(ttk.Frame):
    def __init__(self, parent, on_start):
        super().__init__(parent, padding=10)
        self.on_start = on_start
        self.vars = {}
        defaults = SimConfig()

        # left: program
        left = ttk.Frame(self)
        left.pack(side="left", fill="both", expand=True)
        bar = ttk.Frame(left)
        bar.pack(fill="x")
        ttk.Button(bar, text="Load program file...", command=self.load_file).pack(side="left")
        self.file_label = ttk.Label(bar, text="")
        self.file_label.pack(side="left", padx=8)
        self.program = tk.Text(left, width=34, font=("Consolas", 11), undo=True)
        self.program.pack(fill="both", expand=True, pady=6)
        if DEFAULT_PROGRAM.exists():
            self.set_program(DEFAULT_PROGRAM)

        mode = ttk.LabelFrame(left, text="Mode", padding=6)
        mode.pack(fill="x")
        self.mode = tk.StringVar(value="tomasulo")
        ttk.Radiobutton(mode, text="Tomasulo (out of order)", value="tomasulo",
                        variable=self.mode).pack(side="left")
        ttk.Radiobutton(mode, text="Regular pipeline (in order)", value="pipeline",
                        variable=self.mode).pack(side="left", padx=12)
        ttk.Button(left, text="Start simulation  ▶", command=self.start).pack(fill="x", pady=8)

        # right: numbers, in two columns so it fits a 1280x720 screen
        col1 = ttk.Frame(self)
        col1.pack(side="left", fill="y", padx=(12, 0))
        col2 = ttk.Frame(self)
        col2.pack(side="left", fill="y", padx=(8, 0))
        self.number_box(col1, "Execution latency (cycles)", "lat", LATENCIES, defaults.latencies)
        self.number_box(col1, "Station / buffer sizes", "size", STATIONS, defaults.station_sizes)
        self.number_box(col2, "Cache and bus", "cache", CACHE, vars(defaults))
        self.regs = self.text_box(col2, "Registers  (R1 = 5, F4 = 2.5)", DEFAULT_REGS)
        self.memory = self.text_box(col2, "Memory  (address = double)", DEFAULT_MEMORY)

    def number_box(self, parent, title, section, fields, defaults):
        box = ttk.LabelFrame(parent, text=title, padding=6)
        box.pack(fill="x", pady=(0, 8))
        for row, (key, label) in enumerate(fields):
            ttk.Label(box, text=label).grid(row=row, column=0, sticky="w")
            var = tk.StringVar(value=str(defaults[key]))
            ttk.Spinbox(box, from_=0, to=100000, width=8, textvariable=var).grid(row=row, column=1, padx=6)
            self.vars[section, key] = var   # (section, key): "FP_ADD" is both a latency and a station

    def text_box(self, parent, title, default):
        box = ttk.LabelFrame(parent, text=title, padding=4)
        box.pack(fill="both", expand=True, pady=(0, 6))
        text = tk.Text(box, width=26, height=5, font=("Consolas", 10))
        text.pack(fill="both", expand=True)
        text.insert("1.0", default)
        return text

    def load_file(self):
        path = filedialog.askopenfilename(filetypes=[("Assembly", "*.asm *.txt *.s"), ("All", "*.*")])
        if path:
            self.set_program(Path(path))

    def set_program(self, path):
        self.program.delete("1.0", "end")
        self.program.insert("1.0", path.read_text(encoding="utf-8"))
        self.file_label.config(text=path.name)

    def read_config(self):
        """Read the form into a SimConfig. Raises ValueError with a readable message."""
        def number(section, key, label, minimum):
            text = self.vars[section, key].get()
            try:
                value = int(text)
            except ValueError:
                raise ValueError(f"{label}: '{text}' is not a whole number")
            if value < minimum:
                raise ValueError(f"{label} must be at least {minimum}")
            return value

        cfg = SimConfig()
        cfg.latencies = {key: number("lat", key, label, 1) for key, label in LATENCIES}
        cfg.station_sizes = {key: number("size", key, label, 1) for key, label in STATIONS}
        for key, label in CACHE:
            setattr(cfg, key, number("cache", key, label, 0 if key == "miss_penalty" else 1))
        if cfg.cache_size < cfg.block_size:
            raise ValueError("Cache size must be at least one block")

        for name, value in parse_pairs(self.regs.get("1.0", "end"), r"[RrFf]\d+", "Registers"):
            name = name.upper()
            if int(name[1:]) > 31:
                raise ValueError(f"Registers: {name} does not exist (0-31)")
            (cfg.initial_int_regs if name[0] == "R" else cfg.initial_fp_regs)[name] = \
                int(float(value)) if name[0] == "R" else float(value)
        for addr, value in parse_pairs(self.memory.get("1.0", "end"), r"\d+", "Memory"):
            if int(addr) + 8 > cfg.memory_size:
                raise ValueError(f"Memory: address {addr} is outside 0-{cfg.memory_size - 8}")
            cfg.initial_memory[int(addr)] = float(value)
        return cfg

    def start(self):
        self.on_start(self.program.get("1.0", "end"), self.mode.get())


def parse_pairs(text, key_pattern, what):
    """'A = 1.5' pairs, one per line or comma separated."""
    pairs = []
    for item in re.split(r"[,\n]", text):
        if not item.strip():
            continue
        m = re.fullmatch(rf"\s*({key_pattern})\s*=\s*(-?\d+(\.\d+)?)\s*", item)
        if not m:
            raise ValueError(f"{what}: can't read '{item.strip()}' (write it like 'F4 = 2.5')")
        pairs.append((m.group(1), m.group(2)))
    return pairs
