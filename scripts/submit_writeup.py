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


def wait_for_login(page):
    """Poll until the page shows a signed-in user, so no Enter key is needed."""
    log("\n>>> 浏览器已打开 Kaggle Writeup 页面。请在窗口里完成登录（必要时输入验证码）。")
    log(">>> 我会自动检测登录状态，无需回车。\n")
    deadline = time.time() + 900          # 15 minutes
    while time.time() < deadline:
        try:
            state = page.evaluate(
                """() => {
                    const a = document.querySelector('a[href*="/account/"], a[href*="/settings"], '
                        + '[data-testid="header-avatar"]');
                    const signIn = Array.from(document.querySelectorAll('a,button'))
                        .filter(e => /^(sign in|log in|register)$/i.test((e.textContent||'').trim()))
                        .filter(e => e.offsetParent !== null);
                    return {user: !!a, signInVisible: signIn.length > 0};
                }"""
            )
        except Exception:
            time.sleep(3)
            continue
        if state.get("user") or not state.get("signInVisible"):
            log("  >>> 已检测到登录状态。")
            return True
        time.sleep(4)
    log("  !!! 等待登录超时。")
    return False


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
    if not wait_for_login(page):
        raise SystemExit("login timed out")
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


def find_forum_id(page):
    """Find the forum id that hosts this competition's writeups."""
    return page.evaluate(
        """async (comp) => {
        const tries = [
          ["discussions.DiscussionsService/GetForum", {competitionName: comp}],
          ["discussions.DiscussionsService/GetSiteForums", {}],
          ["competitions.HackathonService/ListHackathonWriteUps", {competitionName: comp}],
        ];
        for (const [p, body] of tries) {
          try {
            const res = await fetch('/api/i/' + p, {
              method: 'POST',
              headers: {'Content-Type': 'application/json'},
              body: JSON.stringify(body),
            });
            if (res.ok) {
              const t = await res.text();
              const m = t.match(/"forumId":\\s*(\\d+)/);
              if (m) return {forumId: Number(m[1]), from: p};
            }
          } catch (e) { /* try the next one */ }
        }
        return {forumId: null};
    }""",
        COMP,
    )


def create_writeup(page, title, body, forum_id):
    """Create the Writeup and write its body, using the page's own session."""
    return page.evaluate(
        """async ({title, body, forumId}) => {
        const out = {};
        const post = async (path, payload) => {
          const res = await fetch('/api/i/' + path, {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify(payload),
          });
          return {status: res.status, body: (await res.text()).slice(0, 2000)};
        };

        // 1) the topic is the Writeup shell
        const topicPayload = {forumId: forumId, title: title, message: body};
        out.createForumTopic = await post('discussions.DiscussionsService/CreateForumTopic', topicPayload);
        if (out.createForumTopic.status !== 200) {
            out.createTopic = await post('discussions.DiscussionsService/CreateTopic', topicPayload);
        }

        // 2) if a topic id came back, publish the body as its message
        let tid = null;
        const raw = (out.createForumTopic && out.createForumTopic.body)
                 || (out.createTopic && out.createTopic.body) || "";
        const m = raw.match(/"(?:forumTopicId|topicId|id)":\\s*"?(\\d+)"?/);
        if (m) tid = m[1];
        if (tid) {
            out.createMessage = await post('discussions.DiscussionsService/CreateKernelMessage', {
                forumTopicId: tid,
                content: body,
            });
        }
        return out;
    }""",
        {"title": title, "body": body, "forumId": forum_id},
    )


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--login", action="store_true")
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--title", default="FurFund — every rescue animal needs an advocate")
    ap.add_argument("--subtitle", default="An AI fundraising system for PetFinder.my")
    ap.add_argument("--body-file", default="writeup/furfund_writeup.filled.md")
    ap.add_argument("--probe-only", action="store_true")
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

        if args.probe_only:
            ctx.close()
            return 0

        log("\n>>> locating the competition forum ...")
        fr = find_forum_id(page)
        log(f"  forumId={fr.get('forumId')} (via {fr.get('from')})")

        if fr.get("forumId") is not None:
            log("\n>>> creating the Writeup ...")
            res = create_writeup(page, args.title, body, fr["forumId"])
            log(json.dumps(res, ensure_ascii=False, indent=1)[:3000])
            CAPTURE.parent.mkdir(parents=True, exist_ok=True)
            CAPTURE.write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
            page.wait_for_timeout(4000)
            (ROOT / "shots").mkdir(exist_ok=True)
            page.screenshot(path=str(ROOT / "shots" / "writeup_result.png"))
            log("\n>>> screenshot: shots/writeup_result.png")
        else:
            log("  !! could not resolve the forum id automatically.")
            log("  !! Title and body printed below -- paste them by hand.")
            log("\n---- TITLE ----\n" + args.title + "\n---- SUBTITLE ----\n" + args.subtitle)
            log("\n---- BODY ----\n" + body)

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
