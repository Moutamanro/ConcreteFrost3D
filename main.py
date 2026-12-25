"""Start the application, or run a saved project without the window:  python main.py project.json --out results"""
import argparse
import sys
from pathlib import Path


def main():
    a = argparse.ArgumentParser(description="ConcreteFrost3D")
    a.add_argument("project", nargs="?", help="project file (.json) to run without the window")
    a.add_argument("--out", default="results", help="output folder")
    a = a.parse_args()
    if not a.project:
        from frostlab.gui import main as gui
        return gui()
    from frostlab import model as M
    try:
        res = M.run(M.load(Path(a.project).read_text(encoding="utf-8")))
    except (OSError, ValueError) as e:
        print(f"Cannot run {a.project}: {e}")
        return 1
    out = Path(a.out) / Path(a.project).stem
    M.save(out, res)
    for r in res["cubes"]:
        print(f"cube {r['slot'] + 1:2d}  {r['mix']['name']:24s} modulus {100 * r['E'][-1]:5.1f} %  mass loss {r['mass'][-1]:5.2f} %  "
              + (f"below 60 % at cycle {r['fail']}" if r["fail"] else "above 60 %"))
    print(f"Saved in {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
