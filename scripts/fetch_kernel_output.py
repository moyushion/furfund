"""Download a Kaggle kernel's output files in parallel.

The Kaggle CLI downloads kernel output one file at a time, which is far too
slow for a few thousand small files. The output listing gives a direct URL
per file, so we can fetch them concurrently instead.

Usage:
    python scripts/fetch_kernel_output.py --kernel monyzliang/furfund-photo-export \
        --out /tmp/pk --pattern '.*\\.webp'
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import json
import os
import sys
import time
import urllib.request
from pathlib import Path


def list_files(api, owner: str, slug: str):
    from kagglesdk.kernels.types.kernels_api_service import ApiListKernelSessionOutputRequest

    out = []
    token = None
    with api.build_kaggle_client() as k:
        for _ in range(40):
            req = ApiListKernelSessionOutputRequest()
            req.user_name = owner
            req.kernel_slug = slug
            if token:
                req.page_token = token
            resp = k.kernels.kernels_api_client.list_kernel_session_output(req)
            for f in (getattr(resp, "files", None) or []):
                name = getattr(f, "file_name", "") or ""
                url = getattr(f, "url", "") or ""
                if name and url:
                    out.append((name, url))
            token = getattr(resp, "next_page_token", None)
            if not token:
                break
    return out


def fetch(url: str, dest: Path) -> tuple[bool, int]:
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=90) as r:
            data = r.read()
        dest.parent.mkdir(parents=True, exist_ok=True)
        tmp = dest.with_suffix(dest.suffix + ".part")
        tmp.write_bytes(data)
        os.replace(tmp, dest)
        return True, len(data)
    except Exception:
        return False, 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--kernel", required=True, help="owner/slug")
    ap.add_argument("--out", required=True)
    ap.add_argument("--pattern", default=None, help="regex on the file name")
    ap.add_argument("--workers", type=int, default=16)
    ap.add_argument("--list-only", action="store_true")
    args = ap.parse_args()

    import re

    from kaggle.api.kaggle_api_extended import KaggleApi

    api = KaggleApi()
    api.authenticate()
    owner, slug = args.kernel.split("/", 1)

    files = list_files(api, owner, slug)
    if args.pattern:
        rx = re.compile(args.pattern)
        files = [(n, u) for n, u in files if rx.search(n)]
    print(f"files listed: {len(files)}")

    if args.list_only:
        for n, _ in files[:20]:
            print("  ", n)
        return 0

    out = Path(args.out)
    done = skipped = failed = 0
    total_bytes = 0
    t0 = time.time()
    with cf.ThreadPoolExecutor(args.workers) as ex:
        futs = {ex.submit(fetch, u, out / n): n for n, u in files}
        for i, fut in enumerate(cf.as_completed(futs)):
            ok, nb = fut.result()
            if ok:
                done += 1
                total_bytes += nb
            else:
                failed += 1
            if (i + 1) % 200 == 0:
                rate = (i + 1) / max(time.time() - t0, 0.1)
                print(f"  {i+1}/{len(files)}  {done} ok  {failed} failed  "
                      f"{total_bytes/1024/1024:.1f} MB  {rate:.0f}/s", flush=True)
    print(f"done: {done} ok, {failed} failed, {total_bytes/1024/1024:.1f} MB "
          f"in {time.time()-t0:.0f}s")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
