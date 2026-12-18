"""Run a notebook section on the GPU box before pushing it to Kaggle.

Kaggle runs take ~45 minutes, and a missing import or a wrong API call costs
the whole run. Parts of the notebook need only the libraries the GPU box
already has (lightgbm, catboost, torch), so they can be executed there first.

This extracts the cells that define a section, prepends the imports the
notebook makes in its earlier cells, and runs the result on the box.

Usage:
    python scripts/run_notebook_section.py --kernel-script nb_abuse.py
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PRELUDE = (
    "import random, math, json, hashlib, warnings, os\n"
    "from pathlib import Path\n"
    "from collections import Counter\n"
    "import numpy as np\n"
    "import pandas as pd\n"
    "import lightgbm as lgb\n"
    "import catboost\n"
    "SEED = 20261217\n"
    "OUT = Path('/tmp/nbout')\n"
    "OUT.mkdir(parents=True, exist_ok=True)\n"
)


def extract(path: Path, markers: list[str]) -> str:
    nb = json.loads(path.read_text(encoding="utf-8"))
    code = [("".join(c["source"]), i) for i, c in enumerate(nb["cells"])
            if c["cell_type"] == "code"]
    parts = []
    for marker in markers:
        hit = next((s for s, _ in code if marker in s), None)
        if hit is None:
            raise SystemExit(f"marker not found: {marker!r}")
        parts.append(hit)
    return PRELUDE + "\n".join(parts)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--notebook", default="notebooks/furfund_analysis.ipynb")
    ap.add_argument("--marker", action="append", required=True,
                    help="a marker that identifies a cell (repeatable, in order)")
    ap.add_argument("--local", default="", help="write the extracted script here")
    ap.add_argument("--run", action="store_true", help="run it on the GPU box")
    args = ap.parse_args()

    src = extract(Path(args.notebook), args.marker)
    if args.local:
        Path(args.local).write_text(src, encoding="utf-8")
        print(f"wrote {args.local} ({len(src)} chars)")

    if args.run:
        remote = "/home/mony/petfinder/nb_section.py"
        local = Path(args.local or "nb_section.py")
        if not local.exists():
            local.write_text(src, encoding="utf-8")
        subprocess.run([sys.executable, str(ROOT / "ssh.py"), "--put", str(local), remote],
                       check=True)
        r = subprocess.run([sys.executable, str(ROOT / "ssh.py"),
                            "/home/mony/anaconda3/bin/python " + remote],
                           capture_output=True, text=True)
        print(r.stdout[-4000:])
        if r.stderr.strip():
            print(r.stderr[-2500:], file=sys.stderr)
        return r.returncode
    return 0


if __name__ == "__main__":
    sys.exit(main())
