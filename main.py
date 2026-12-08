"""Entry point.

    python main.py            open the simulator (pick program and settings in the Setup tab)
    python main.py --fake     GUI on made-up data
"""
import argparse

from gui.app import run


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fake", action="store_true", help="use the fake engine")
    args = ap.parse_args()
    if args.fake:
        from gui.fake_engine import FakeEngine
        run(FakeEngine())
    else:
        run()


if __name__ == "__main__":
    main()
