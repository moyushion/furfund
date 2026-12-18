"""Download the artefacts a Kaggle kernel produced.

The public notebook writes its full artefact set to /kaggle/working/furfund_artifacts
(900 animals with their model outputs, the exported photos, the trust model and
the summary metrics). This script pulls that bundle down so the deployed app
and the public notebook come from the SAME execution -- which is the point:
a judge can re-run the notebook and get the numbers behind the live system.

Usage:
    python scripts/fetch_kernel_artifacts.py --slug monyzliang/furfund-analysis --out app
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path


def run(cmd: list[str]) -> int:
    print("+", " ".join(cmd), flush=True)
    return subprocess.call(cmd)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--slug", default="monyzliang/furfund-analysis")
    ap.add_argument("--out", default="app", help="app directory to populate")
    ap.add_argument("--work", default=".workbuddy/kernel_out")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    work = Path(args.out) / ".kernel_work"
    if work.exists():
        shutil.rmtree(work)
    work.mkdir(parents=True, exist_ok=True)

    if run(["kaggle", "kernels", "output", args.slug, "-p", str(work), "--force"]) != 0:
        print("failed to fetch the kernel output", file=sys.stderr)
        return 1

    src = work / "furfund_artifacts"
    if not src.exists():
        # the kernel may have been run with a different folder name
        cands = [p for p in work.iterdir() if p.is_dir()]
        if not cands:
            print("no artefact folder in the kernel output", file=sys.stderr)
            return 1
        src = cands[0]
    print(f"artefacts at {src}")

    out = Path(args.out)
    (out / "data").mkdir(parents=True, exist_ok=True)
    (out / "img").mkdir(parents=True, exist_ok=True)

    for name in ("meta.json", "pets.json", "leaderboard.json",
                 "trust_model.json", "trust_features.json", "summary.json"):
        p = src / name
        if p.exists():
            shutil.copy2(p, out / "data" / name)
            print("  data/" + name)

    src_img = src / "img"
    if src_img.exists():
        n = 0
        for p in src_img.glob("*"):
            if p.is_file():
                shutil.copy2(p, out / "img" / p.name)
                n += 1
        print(f"  img/ -> {n} files")

    # keep the summary next to the repo artefacts for the writeup filler
    repo_art = Path("artifacts")
    repo_art.mkdir(exist_ok=True)
    if (src / "summary.json").exists():
        shutil.copy2(src / "summary.json", repo_art / "summary.json")
        print("  artifacts/summary.json")

    meta = out / "data" / "meta.json"
    if meta.exists():
        m = json.loads(meta.read_text(encoding="utf-8"))
        print("stats:", json.dumps(m.get("stats", {}), indent=1))

    shutil.rmtree(work, ignore_errors=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
