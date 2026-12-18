"""Run the notebook's self-contained sections locally, before pushing to Kaggle.

Parts of the notebook do not need the competition data -- the abuse-model
generator and its feature extraction are pure numpy/random. Running those
locally catches the class of bug that otherwise costs a half-hour Kaggle run
before it fails (a missing import, an empty-list access).

Usage:
    python scripts/test_notebook_locally.py notebooks/furfund_analysis.ipynb
"""
from __future__ import annotations

import ast
import json
import re
import sys
from pathlib import Path


def cells(path: Path) -> list[tuple[str, int]]:
    nb = json.loads(path.read_text(encoding="utf-8"))
    return [("".join(c["source"]), i)
            for i, c in enumerate(nb["cells"]) if c["cell_type"] == "code"]


def find_cells(code: list[tuple[str, int]], names: list[str]) -> list[str]:
    """Collect the code cells that define any of the given functions."""
    out = []
    for src, _ in code:
        defs = re.findall(r"^def (\w+)", src, re.M)
        if any(d in names for d in defs):
            out.append(src)
    return out


def main() -> int:
    path = Path(sys.argv[1] if len(sys.argv) > 1 else "notebooks/furfund_analysis.ipynb")
    code = cells(path)
    failures = []

    # 1. every name used is defined or imported
    sys.path.insert(0, str(path.resolve().parents[1]))
    from scripts.check_notebook import check  # type: ignore

    undefined = check(path)
    if undefined:
        failures.append("undefined names: " + ", ".join(n for _, n in undefined))
    else:
        print("OK   every name used is defined or imported")

    # 2. the abuse-model generator and feature extraction run end to end
    wanted = ["diurnal_hour", "make_human", "generate_accounts", "entropy", "extract"]
    parts = find_cells(code, wanted)
    if len(parts) < 3:
        failures.append("could not locate the abuse-model cells")
    else:
        import numpy as np

        src = "import random, math, numpy as np\nSEED = 20261217\n" + "\n".join(parts)
        ns: dict = {}
        try:
            exec(compile(src, "nb_trust", "exec"), ns)  # noqa: S102
        except Exception as e:
            failures.append(f"abuse-model cells did not import: {type(e).__name__}: {e}")
        else:
            accounts = ns["generate_accounts"](n_humans=250, n_captive=25)
            ip_counts: dict[str, int] = {}
            dev_counts: dict[str, int] = {}
            for a in accounts:
                for ip in a.ips:
                    ip_counts[ip] = ip_counts.get(ip, 0) + 1
                for d in a.devices:
                    dev_counts[d] = dev_counts.get(d, 0) + 1
            ok = fail = 0
            first = None
            for a in accounts:
                try:
                    ns["extract"](a, ip_counts, dev_counts)
                    ok += 1
                except Exception as e:
                    fail += 1
                    if first is None:
                        first = f"{a.kind}: {type(e).__name__}: {e}"
            if fail:
                failures.append(f"abuse feature extraction: {fail}/{len(accounts)} failed ({first})")
            else:
                print(f"OK   abuse-model features extracted for {ok} accounts")

    # 3. every code cell parses
    bad = []
    for src, i in code:
        try:
            ast.parse(src)
        except SyntaxError as e:
            bad.append(f"cell {i}: {e}")
    if bad:
        failures.append("syntax errors: " + "; ".join(bad))
    else:
        print(f"OK   {len(code)} code cells parse")

    if failures:
        print("\nFAILED:")
        for f in failures:
            print("  -", f)
        return 1
    print("\nall local checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
