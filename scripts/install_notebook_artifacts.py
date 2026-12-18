"""Install the artefacts the public notebook produced.

The notebook writes its full artefact set to /kaggle/working/furfund_artifacts.
This pulls it down and installs it into the app, so the live demo and the
public notebook come from the same execution -- a judge can re-run the
notebook and get the numbers behind the system they are clicking on.

It also re-fills the writeup from the notebook's own summary.json, so the
numbers in the writeup are the notebook's numbers.

Usage:
    python scripts/install_notebook_artifacts.py --kernel monyzliang/furfund-analysis
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--kernel", default="monyzliang/furfund-analysis")
    ap.add_argument("--work", default=str(ROOT / ".workbuddy" / "kernel_out"))
    ap.add_argument("--app", default=str(ROOT / "app"))
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    work = Path(args.work)
    if work.exists():
        shutil.rmtree(work)
    work.mkdir(parents=True, exist_ok=True)

    print(f"fetching {args.kernel} ...")
    r = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "fetch_kernel_output.py"),
         "--kernel", args.kernel, "--out", str(work),
         "--pattern", r".*\.(json|webp|tar\.gz|npy)$", "--workers", "24"],
        capture_output=True, text=True)
    print(r.stdout[-2000:])
    if r.returncode not in (0, 1):
        print(r.stderr[-1500:], file=sys.stderr)
        return 1

    # the artefacts live under furfund_artifacts/ (or at the root)
    cands = [p for p in work.iterdir() if p.is_dir()]
    src = None
    for c in cands:
        if (c / "pets.json").exists():
            src = c
            break
    if src is None:
        for c in cands:
            if any(p.name == "pets.json" for p in c.iterdir()):
                src = c
                break
    if src is None:
        print("!! no pets.json in the kernel output")
        return 1
    print(f"artefacts at {src}")

    app = Path(args.app)
    (app / "data").mkdir(parents=True, exist_ok=True)
    (app / "img").mkdir(parents=True, exist_ok=True)

    for name in ("meta.json", "pets.json", "leaderboard.json",
                 "trust_model.json", "trust_features.json", "summary.json"):
        p = src / name
        if p.exists():
            if not args.dry_run:
                shutil.copy2(p, app / "data" / name)
            print(f"  data/{name}  ({p.stat().st_size//1024} KB)")

    src_img = src / "img"
    if src_img.exists():
        n = 0
        for p in src_img.glob("*.webp"):
            if not args.dry_run:
                shutil.copy2(p, app / "img" / p.name)
            n += 1
        print(f"  img/  {n} photos")

    repo_art = ROOT / "artifacts"
    repo_art.mkdir(exist_ok=True)
    if (src / "summary.json").exists() and not args.dry_run:
        shutil.copy2(src / "summary.json", repo_art / "summary.json")
        print("  artifacts/summary.json")

    if args.dry_run:
        return 0

    # re-fill the writeup from the notebook's own numbers
    meta = json.loads((app / "data" / "meta.json").read_text(encoding="utf-8"))
    pets = json.loads((app / "data" / "pets.json").read_text(encoding="utf-8"))["pets"]
    real = [q for q in pets if "placeholder" not in q.get("photo", "")]
    print(f"\ncatalogue: {len(pets)} animals, {len(real)} with a real photo "
          f"({len(real)/max(len(pets),1)*100:.0f}%)")
    print(f"cost per 1,000 users: RM {meta['cost']['total']}")
    print(f"5-class accuracy: {meta['stats']['cv_accuracy']}")

    if (repo_art / "summary.json").exists():
        subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "fill_writeup.py"),
             "--summary", str(repo_art / "summary.json"),
             "--meta", str(app / "data" / "meta.json"),
             "--out", str(ROOT / "writeup" / "furfund_writeup.filled.md"),
             "--app-url", "https://furfund-petfinder.app.workbuddy.host/?sharecode=TLXGEQJSQI"],
            check=False)
    shutil.rmtree(work, ignore_errors=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
