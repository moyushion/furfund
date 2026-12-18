#!/usr/bin/env python
"""Robust parallel range downloader for the Kaggle competition bundle.

bash + curl lost bytes under high concurrency; this version downloads each
range with urllib, verifies the byte count, and retries until a chunk is
exactly the right size. It resumes from the CURRENT size of every part file,
so it is safe to run repeatedly.

    python fetch_ranges.py --dest /home/mony/petfinder --workers 24
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

CFG = "/home/mony/.kaggle/kaggle.json"
API = "https://www.kaggle.com/api/v1/competitions/data/download-all/petfinder-ai-fur-good"
PARTS = 16


def resolve_url() -> str:
    cfg = json.load(open(CFG))
    auth = base64.b64encode(f"{cfg['username']}:{cfg['key']}".encode()).decode()
    req = urllib.request.Request(API, method="GET")
    req.add_header("Authorization", "Basic " + auth)
    with urllib.request.urlopen(req, timeout=60) as r:
        url = r.geturl()
    if not url or "googleapis" not in url:
        raise SystemExit(f"unexpected redirect: {url[:120]}")
    return url


def remote_size(url: str) -> int:
    req = urllib.request.Request(url, method="HEAD")
    with urllib.request.urlopen(req, timeout=60) as r:
        return int(r.headers["Content-Length"])


def fetch_range(url: str, start: int, end: int, out: Path, attempts: int = 8) -> bool:
    want = end - start + 1
    if out.exists() and out.stat().st_size == want:
        return True
    for attempt in range(attempts):
        try:
            req = urllib.request.Request(url)
            req.add_header("Range", f"bytes={start}-{end}")
            with urllib.request.urlopen(req, timeout=300) as r:
                data = r.read()
            if len(data) == want:
                tmp = out.with_suffix(out.suffix + ".part")
                tmp.write_bytes(data)
                tmp.replace(out)
                return True
            print(f"    short read {len(data)}/{want} for {out.name} (attempt {attempt+1})")
        except Exception as e:  # noqa: BLE001
            print(f"    error {out.name}: {type(e).__name__} {str(e)[:80]}")
        time.sleep(2 + attempt * 2)
    return False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dest", default="/home/mony/petfinder")
    ap.add_argument("--workers", type=int, default=24)
    ap.add_argument("--sub-mb", type=int, default=8)
    args = ap.parse_args()

    dest = Path(args.dest)
    parts_dir = dest / "parts"
    tails_dir = dest / "tails"
    parts_dir.mkdir(parents=True, exist_ok=True)
    tails_dir.mkdir(parents=True, exist_ok=True)

    url = resolve_url()
    size = remote_size(url)
    chunk = (size + PARTS - 1) // PARTS
    sub = args.sub_mb * 1024 * 1024
    print(f"size={size} chunk={chunk} sub={sub} workers={args.workers}", flush=True)

    jobs = []
    for i in range(PARTS):
        s = i * chunk
        e = min(s + chunk - 1, size - 1)
        want = e - s + 1
        pf = parts_dir / f"p{i:03d}"
        have = pf.stat().st_size if pf.exists() else 0
        if have >= want:
            print(f"part {i:02d} complete ({have}/{want})", flush=True)
            continue
        start = s + have
        j = 0
        while start <= e:
            ee = min(start + sub - 1, e)
            jobs.append((start, ee, tails_dir / f"t{i:03d}_{j:03d}"))
            start = ee + 1
            j += 1
        print(f"part {i:02d}: have {have}, need {want - have} in {j} chunks", flush=True)

    print(f"{len(jobs)} chunk jobs", flush=True)
    done = 0
    failed = []
    with ThreadPoolExecutor(max_workers=args.workers) as ex:
        futs = {ex.submit(fetch_range, url, s, e, p): (s, e, p) for s, e, p in jobs}
        for fut in as_completed(futs):
            s, e, p = futs[fut]
            try:
                ok = fut.result()
            except Exception as ex2:  # noqa: BLE001
                ok = False
                print("  exception:", ex2)
            done += 1
            if not ok:
                failed.append((s, e, p))
            if done % 20 == 0 or done == len(jobs):
                print(f"  {done}/{len(jobs)} chunks done", flush=True)

    if failed:
        print(f"FAILED {len(failed)} chunks:", flush=True)
        for s, e, p in failed[:10]:
            print("   ", p.name, s, e)
        sys.exit(2)

    # ---- assemble
    print("assembling parts ...", flush=True)
    for i in range(PARTS):
        s = i * chunk
        e = min(s + chunk - 1, size - 1)
        want = e - s + 1
        pf = parts_dir / f"p{i:03d}"
        have = pf.stat().st_size if pf.exists() else 0
        if have >= want:
            continue
        for tp in sorted(tails_dir.glob(f"t{i:03d}_*")):
            with open(tp, "rb") as fh:
                while True:
                    buf = fh.read(1 << 22)
                    if not buf:
                        break
                    with open(pf, "ab") as out:
                        out.write(buf)
        new = pf.stat().st_size
        if new != want:
            print(f"PART {i} BAD {new}/{want}")
            sys.exit(3)
        print(f"part {i:02d} -> {new}", flush=True)

    with open(dest / "data.zip", "wb") as out:
        for i in range(PARTS):
            with open(parts_dir / f"p{i:03d}", "rb") as fh:
                while True:
                    buf = fh.read(1 << 22)
                    if not buf:
                        break
                    out.write(buf)
    final = (dest / "data.zip").stat().st_size
    print(f"data.zip = {final} / {size}", flush=True)
    if final == size:
        print("ASSEMBLED_OK", flush=True)
        for p in (parts_dir, tails_dir):
            for f in p.iterdir():
                f.unlink()
    else:
        print("ASSEMBLE_FAILED", flush=True)
        sys.exit(4)


if __name__ == "__main__":
    main()
