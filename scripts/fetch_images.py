#!/usr/bin/env python
"""Fast, polite parallel downloader for the PetFinder.my training photos.

The bulk `download-all` bundle is throttled hard by Kaggle, but the per-file
endpoint is fast. This keeps a *bounded* window of requests in flight so we
never hammer the API, resolves each file's signed URL, and pulls the bytes.

    python fetch_images.py --workers 24
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

CFG = os.path.expanduser("~/.kaggle/kaggle.json")
API = "https://www.kaggle.com/api/v1/competitions/data/download/petfinder-ai-fur-good/"
COMP_PREFIX = "petfinder-adoption-prediction/train_images/"

_lock = threading.Lock()
_stats = {"ok": 0, "skip": 0, "fail": 0}


def auth_header() -> str:
    cfg = json.load(open(CFG))
    return "Basic " + base64.b64encode(f"{cfg['username']}:{cfg['key']}".encode()).decode()


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """Do not follow the redirect: we want the signed GCS URL, and forwarding
    the Kaggle Authorization header to GCS makes it reject the request."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


_opener = urllib.request.build_opener(_NoRedirect)


def signed_url(ref: str, auth: str):
    req = urllib.request.Request(API + urllib.parse.quote(ref, safe=""), method="GET")
    req.add_header("Authorization", auth)
    try:
        with _opener.open(req, timeout=60) as r:
            return r.geturl()
    except urllib.error.HTTPError as e:
        if e.code in (301, 302, 303, 307, 308):
            loc = e.headers.get("Location")
            return loc
        if e.code in (404, 403):
            return None
        return None
    except Exception:
        return None


def fetch(url: str, out: Path, attempts: int = 4) -> bool:
    for attempt in range(attempts):
        try:
            req = urllib.request.Request(url)
            with urllib.request.urlopen(req, timeout=120) as r:
                data = r.read()
            if not data:
                raise IOError("empty body")
            tmp = out.with_suffix(".part")
            tmp.write_bytes(data)
            tmp.replace(out)
            return True
        except Exception:  # noqa: BLE001
            time.sleep(1 + attempt * 2)
    return False


def worker(refs, auth, dest, q):
    """Each worker resolves and downloads one file at a time."""
    while True:
        try:
            ref, out = q.get_nowait()
        except Exception:
            return
        if out.exists() and out.stat().st_size > 0:
            with _lock:
                _stats["skip"] += 1
            q.task_done()
            continue
        url = signed_url(ref, auth)
        ok = bool(url) and fetch(url, out)
        with _lock:
            _stats["ok" if ok else "fail"] += 1
        q.task_done()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--train-csv", default="/home/mony/petfinder/meta/train.csv")
    ap.add_argument("--dest", default="/home/mony/petfinder/data/train_images")
    ap.add_argument("--workers", type=int, default=24)
    ap.add_argument("--max-per-pet", type=int, default=30)
    ap.add_argument("--limit", type=int, default=0)
    args = ap.parse_args()

    import pandas as pd
    from queue import Queue

    df = pd.read_csv(args.train_csv)
    if args.limit:
        df = df.head(args.limit)
    dest = Path(args.dest)
    dest.mkdir(parents=True, exist_ok=True)
    auth = auth_header()

    refs = []
    for _, r in df.iterrows():
        pid = r["PetID"]
        n = int(r.get("PhotoAmt") or 0)
        for i in range(1, min(n, args.max_per_pet) + 1):
            refs.append((f"{COMP_PREFIX}{pid}-{i}.jpg", dest / f"{pid}-{i}.jpg"))
    print(f"{len(df)} pets -> {len(refs)} photo refs, workers={args.workers}", flush=True)

    q: Queue = Queue()
    for item in refs:
        q.put(item)

    threads = []
    for _ in range(args.workers):
        t = threading.Thread(target=worker, args=(refs, auth, dest, q), daemon=True)
        t.start()
        threads.append(t)

    t0 = time.time()
    total = len(refs)
    while any(t.is_alive() for t in threads):
        time.sleep(10)
        el = time.time() - t0
        done = _stats["ok"] + _stats["skip"] + _stats["fail"]
        rate = done / max(el, 1e-6)
        eta = (total - done) / max(rate, 1e-6) / 60
        print(f"  {done}/{total}  {rate:.1f} files/s  ok={_stats['ok']} skip={_stats['skip']} "
              f"fail={_stats['fail']}  eta={eta:.1f} min", flush=True)
    for t in threads:
        t.join()

    el = time.time() - t0
    print(f"done in {el:.0f}s  ok={_stats['ok']} skip={_stats['skip']} fail={_stats['fail']}", flush=True)
    print(f"images on disk: {len(list(dest.glob('*.jpg')))}", flush=True)


if __name__ == "__main__":
    main()
