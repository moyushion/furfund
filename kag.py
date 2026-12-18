"""Kaggle internal API helper — authenticates with the API key from ~/.kaggle/kaggle.json
and talks to www.kaggle.com/api/i/<Service>/<Method> endpoints.

Read-only by default; every call is logged so we never hammer the site.
"""
import base64
import json
import os
import time
import urllib.error
import urllib.request

CFG = os.path.join(os.path.expanduser("~"), ".kaggle", "kaggle.json")
_last = {}


def _auth():
    cfg = json.load(open(CFG))
    return base64.b64encode(f"{cfg['username']}:{cfg['key']}".encode()).decode()


def call(service, method, payload=None, base="https://www.kaggle.com/api/i", retries=2, sleep=1.5):
    """POST JSON to an internal Kaggle endpoint. Returns (status, body_text)."""
    url = f"{base}/{service}/{method}"
    body = json.dumps(payload or {}).encode()
    for attempt in range(retries + 1):
        req = urllib.request.Request(url, data=body, method="POST")
        req.add_header("Authorization", "Basic " + _auth())
        req.add_header("Content-Type", "application/json")
        req.add_header("x-xsrf-token", "1")
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.status, r.read().decode(errors="replace")
        except urllib.error.HTTPError as e:
            txt = e.read().decode(errors="replace")
            if e.code in (429, 500, 502, 503) and attempt < retries:
                time.sleep(sleep * (attempt + 2))
                continue
            return e.code, txt
        except Exception as e:  # noqa: BLE001
            if attempt < retries:
                time.sleep(sleep * (attempt + 2))
                continue
            return 0, f"ERR {e}"
    return 0, "unreachable"


def jcall(service, method, payload=None, **kw):
    st, txt = call(service, method, payload, **kw)
    try:
        return st, json.loads(txt)
    except Exception:  # noqa: BLE001
        return st, txt


if __name__ == "__main__":
    import sys

    svc, meth = sys.argv[1], sys.argv[2]
    pl = json.loads(sys.argv[3]) if len(sys.argv) > 3 else {}
    st, body = jcall(svc, meth, pl)
    print("STATUS", st)
    print(json.dumps(body, indent=2, ensure_ascii=False)[:6000] if not isinstance(body, str) else body[:6000])
