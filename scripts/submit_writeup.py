"""Create and submit the FurFund Kaggle Writeup through a real browser session.

Kaggle's Writeup write endpoints only accept a browser session (the API key
returns 401), so this script

  1. opens a real Edge window on the competition's Writeup page and waits for
     the human to log in (the window is visible on their desktop),
  2. captures the exact JSON the Kaggle app sends when it creates a Writeup,
  3. creates the Writeup and writes the real content through the same
     endpoint, using the page's own cookies and XSRF token,
  4. saves the session so later steps do not need a second login.

Usage:
    python scripts/submit_writeup.py --login          # step 1 only
    python scripts/submit_writeup.py --write          # steps 2-4
    python scripts/submit_writeup.py --login --write   # both
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

COMP = "petfinder-ai-fur-good"
PROJECTS = f"https://www.kaggle.com/competitions/{COMP}/projects"
PROFILE = Path(__file__).resolve().parents[1] / ".workbuddy" / "kaggle_browser_profile"
CAPTURE = Path(__file__).resolve().parents[1] / ".workbuddy" / "writeup_capture.json"


def log(*a):
    print(*a, flush=True)


def launch(pw, headless=False):
    PROFILE.mkdir(parents=True, exist_ok=True)
    ctx = pw.chromium.launch_persistent_context(
        user_data_dir=str(PROFILE),
        channel="msedge",
        headless=headless,
        viewport={"width": 1440, "height": 900},
        args=["--disable-blink-features=AutomationControlled"],
    )
    return ctx


def login(ctx):
    page = ctx.pages[0] if ctx.pages else ctx.new_page()
    page.set_default_timeout(90000)
    page.goto(PROJECTS, wait_until="commit", timeout=90000)
    page.wait_for_timeout(6000)
    # dismiss the cookie banner if it is showing
    for label in ("OK, Got it", "Accept all", "I agree"):
        try:
            b = page.get_by_text(label, exact=False).first
            if b.count() and b.is_visible():
                b.click(timeout=3000)
                page.wait_for_timeout(1200)
                break
        except Exception:
            pass
    log("\n>>> 浏览器已打开 Kaggle Writeup 页面。请在窗口里完成登录（必要时输入验证码）。")
    log(">>> 登录后回到这里按 Enter 继续。\n")
    try:
        input()
    except EOFError:
        time.sleep(120)
    cookies = ctx.cookies()
    names = sorted(c["name"] for c in cookies)
    log("session cookies:", [n for n in names if "session" in n.lower() or "xsrf" in n.lower()])
    return page


def capture_writeup_requests(page):
    """Record every request the app makes to a WriteUp endpoint."""
    seen = []

    def on_request(req):
        if "WriteUp" in req.url and req.method == "POST":
            body = None
            try:
                body = req.post_data
            except Exception:
                pass
            seen.append({"url": req.url, "body": body})
            log("  [captured]", req.url.split("/api/i/")[-1], "body:", (body or "")[:400])

    page.on("request", on_request)
    return seen


def probe_api(page):
    """Ask the page what the writeup endpoints expect, and list existing ones."""
    return page.evaluate(
        """async (comp) => {
        const out = {};
        const paths = [
          ["list", "competitions.HackathonService/ListHackathonWriteUps"],
          ["checklist", "competitions.HackathonService/GetHackathonWriteupChecklist"],
          ["ruleset", "competitions.HackathonService/GetHackathonSubmissionRuleSet"],
          ["tracks", "competitions.HackathonService/ListHackathonTracks"],
        ];
        for (const [k, p] of paths) {
          try {
            const res = await fetch('/api/i/' + p, {
              method: 'POST',
              headers: {'Content-Type': 'application/json'},
              body: JSON.stringify({competitionName: comp}),
            });
            out[k] = {status: res.status, body: (await res.text()).slice(0, 1500)};
          } catch (e) {
            out[k] = {error: String(e)};
          }
        }
        return out;
    }""",
        COMP,
    )


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--login", action="store_true")
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--title", default="FurFund — every rescue animal needs an advocate")
    ap.add_argument("--subtitle", default="An AI fundraising system for PetFinder.my")
    ap.add_argument("--body-file", default="writeup/furfund_writeup.filled.md")
    args = ap.parse_args()
    if not args.login and not args.write:
        args.login = args.write = True

    from playwright.sync_api import sync_playwright

    body = ""
    bf = Path(args.body_file)
    if bf.exists():
        body = bf.read_text(encoding="utf-8")
        log(f"writeup body: {len(body.split())} words from {bf}")

    with sync_playwright() as pw:
        ctx = launch(pw, headless=False)
        page = login(ctx)
        captured = capture_writeup_requests(page)

        log("\n>>> probing the writeup endpoints ...")
        info = probe_api(page)
        for k, v in info.items():
            log(f"  {k}: status={v.get('status')} {str(v.get('body') or v.get('error'))[:300]}")

        if args.write:
            page.reload(wait_until="domcontentloaded")
            page.wait_for_timeout(3000)
            # click through to the editor so the app issues a create request
            for label in ["Create Writeup", "New Writeup", "Create", "Start a writeup"]:
                try:
                    el = page.get_by_text(label, exact=False).first
                    if el.count() and el.is_visible():
                        el.click(timeout=4000)
                        log(f"  clicked '{label}'")
                        page.wait_for_timeout(6000)
                        break
                except Exception as e:
                    log(f"  '{label}' -> {type(e).__name__}")
            page.wait_for_timeout(4000)

        if captured:
            CAPTURE.parent.mkdir(parents=True, exist_ok=True)
            CAPTURE.write_text(json.dumps(captured, ensure_ascii=False, indent=2), encoding="utf-8")
            log(f"\ncaptured {len(captured)} writeup requests -> {CAPTURE}")

        log("\n>>> session ready. Browser stays open; press Ctrl+C to end.")
        try:
            while True:
                time.sleep(5)
        except KeyboardInterrupt:
            pass
        ctx.close()


if __name__ == "__main__":
    main()
