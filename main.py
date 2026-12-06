"""Entry point.

    python main.py --fake                          GUI on made-up data (works now)
    python main.py programs/example_loop.asm       GUI on a real program (needs P1-P4)
    python main.py programs/example_loop.asm --mode pipeline
"""
from __future__ import annotations

import argparse

from gui.app import run


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("program", nargs="?")
    ap.add_argument("--mode", choices=["tomasulo", "pipeline"], default="tomasulo")
    ap.add_argument("--fake", action="store_true", help="use the fake engine (GUI work)")
    args = ap.parse_args()

    if args.fake or not args.program:
        from gui.fake_engine import FakeEngine
        engine = FakeEngine()
    else:
        from sim.config import SimConfig
        from sim.engine_api import create_engine
        from sim.parser import parse_file
        engine = create_engine(args.mode, parse_file(args.program), SimConfig())
    run(engine)


if __name__ == "__main__":
    main()
