#!/usr/bin/env python
"""Report each part's size against the expected chunk length."""
import os, sys, json, base64, urllib.request

CFG = "/home/mony/.kaggle/kaggle.json"
API = "https://www.kaggle.com/api/v1/competitions/data/download-all/petfinder-ai-fur-good"
cfg = json.load(open(CFG))
auth = base64.b64encode(f"{cfg['username']}:{cfg['key']}".encode()).decode()
req = urllib.request.Request(API, method="GET")
req.add_header("Authorization", "Basic " + auth)
with urllib.request.urlopen(req, timeout=60) as r:
    url = r.geturl()
req = urllib.request.Request(url, method="HEAD")
with urllib.request.urlopen(req, timeout=60) as r:
    size = int(r.headers["Content-Length"])
chunk = (size + 15) // 16
print("total", size, "chunk", chunk)
root = "/home/mony/petfinder/parts"
bad = []
for i in range(16):
    p = f"{root}/p{i:03d}"
    have = os.path.getsize(p) if os.path.exists(p) else 0
    want = min(chunk, size - i*chunk)
    flag = "OK " if have == want else "BAD"
    if have != want:
        bad.append((i, have, want))
    print(f"{flag} p{i:03d} {have:>12} / {want}")
print("bad parts:", bad)
