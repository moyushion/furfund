"""Submit the FurFund Kaggle Writeup through a real browser session.

Kaggle's hackathon write endpoints only accept a browser session (an API key
returns 401), and the account must have joined the hackathon before a
Writeup can be created at all -- `ListHackathonWriteUps` answers 403 until
the rules are accepted.

So this script drives a real Edge window:

  1. opens the competition's Writeup page and waits for the human to log in
     (a captcha may appear -- the window is visible on their desktop),
  2. joins the hackathon if the account has not joined yet (accepting the
     rules in whatever dialog appears),
  3. opens the "New Writeup" editor and fills the title, subtitle and body,
  4. prints what the editor looks like so the remaining steps (attaching the
     notebook, uploading the Media Gallery, pressing Submit) can be verified
     by eye.

Usage:
    python scripts/submit_writeup.py
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

COMP = "petfinder-ai-fur-good"
WRITEUPS = f"https://www.kaggle.com/competitions/{COMP}/writeups"
ROOT = Path(__file__).resolve().parents[1]
PROFILE = ROOT / ".workbuddy" / "kaggle_browser_profile"
SHOTS = ROOT / "shots"


def log(*a):
    print(*a, flush=True)


def launch(pw, headless=False):
    PROFILE.mkdir(parents=True, exist_ok=True)
    return pw.chromium.launch_persistent_context(
        user_data_dir=str(PROFILE),
        channel="msedge",
        headless=headless,
        viewport={"width": 1440, "height": 1000},
        args=["--disable-blink-features=AutomationControlled"],
    )


def dismiss_banner(page):
    for label in ("OK, Got it", "Accept all", "I agree", "Accept All Cookies"):
        try:
            b = page.get_by_text(label, exact=False).first
            if b.count() and b.is_visible():
                b.click(timeout=3000)
                page.wait_for_timeout(1200)
                log(f"  dismissed banner: {label}")
                return
        except Exception:
            pass


def page_state(page) -> dict:
    """What the page says about the session.

    Kaggle's header renders "Login" and "Sign Up" as links to
    /account/login and /account/signup, so a bare "is there a link under
    /account/?" test says yes on a signed-out page. The sign-in links are
    the thing to look for: if one of them is on screen, nobody is signed in.
    """
    try:
        return page.evaluate(
            """() => {
                const body = (document.body.innerText || '').toLowerCase();
                const onAuthPage =
                    /sign in with (google|email|facebook|yahoo|apple)/.test(body)
                    || /\\/account\\/login|\\/signin|\\/login/.test(location.pathname);
                const loginLink = Array.from(document.querySelectorAll(
                    'a[href*="/account/login"], a[href*="/account/signup"]'))
                    .some(e => e.offsetParent !== null);
                const accountWidget = !!document.querySelector(
                    '[data-testid="header-avatar"], [data-testid="header-username"], '
                    + 'a[href*="/settings"], a[href*="/account/"]:not([href*="/login"])'
                    + ':not([href*="/signup"]), img[alt*="avatar" i]');
                return {user: accountWidget && !loginLink, loginLink, onAuthPage};
            }"""
        )
    except Exception:
        return {}


def wait_for_login(page, seconds: int = 900):
    """Poll until the page shows a signed-in user, so no Enter key is needed."""
    log("\n>>> 浏览器已打开 Kaggle Writeup 页面。请在窗口里完成登录（必要时输入验证码）。")
    log(f">>> 我会自动检测登录状态，无需回车。等待窗口 {seconds // 60} 分钟。\n")
    deadline = time.time() + seconds
    last_nudge = 0.0
    while time.time() < deadline:
        state = page_state(page)
        if state.get("user"):
            log("  >>> 已检测到登录状态。")
            return True
        if (state.get("onAuthPage") or state.get("loginLink")) and \
                time.time() - last_nudge > 30:
            log("  >>> 页面显示未登录，请点右上角 Login 并完成登录。")
            last_nudge = time.time()
        time.sleep(4)
    log("  !!! 等待登录超时。")
    return False


def has_join_button(page) -> bool:
    try:
        btn = page.get_by_text("Join Hackathon", exact=False).first
        return bool(btn.count() and btn.is_visible())
    except Exception:
        return False


def join_hackathon(page) -> str:
    """Accept the competition rules so a Writeup can be created.

    Returns "joined", "need_login" or "skipped".
    """
    log("\n>>> checking whether the account has joined the hackathon ...")
    try:
        btn = page.get_by_text("Join Hackathon", exact=False).first
        if not (btn.count() and btn.is_visible()):
            log("  already joined.")
            return "joined"

        log("  not joined yet -> clicking 'Join Hackathon'")
        btn.click(timeout=6000)
        page.wait_for_timeout(5000)

        if page_state(page).get("onAuthPage"):
            log("  -> landed on the sign-in page; a live session is required")
            return "need_login"

        # the rules dialog has a checkbox and an accept button
        try:
            boxes = page.locator(
                "div[role=dialog] input[type=checkbox], mat-checkbox, [role=checkbox]")
            for i in range(min(boxes.count(), 4)):
                box = boxes.nth(i)
                if not box.is_visible():
                    continue
                if box.get_attribute("aria-checked") == "true" or \
                        box.get_attribute("checked") is not None:
                    continue
                box.click(timeout=3000)
                log("  ticked a rules checkbox")
                page.wait_for_timeout(800)
        except Exception as e:
            log(f"  checkbox step: {type(e).__name__}")

        for label in ("I agree", "Accept", "Agree", "Accept Rules",
                      "Join Hackathon", "Join", "Submit"):
            try:
                el = page.get_by_text(label, exact=False).first
                if el.count() and el.is_visible():
                    el.click(timeout=4000)
                    log(f"  clicked '{label}'")
                    page.wait_for_timeout(3500)
                    break
            except Exception:
                pass
        return "joined"
    except Exception as e:
        log(f"  join step skipped: {type(e).__name__}: {e}")
    return "skipped"


def describe_editor(page):
    """Report the editor's form controls so the filling logic can adapt."""
    return page.evaluate(
        """() => {
        const out = {inputs: [], textareas: [], editables: [], buttons: []};
        document.querySelectorAll('input:not([type=hidden])').forEach(el => {
            out.inputs.push({
                id: el.id || '', name: el.name || '',
                type: el.type || '', placeholder: el.placeholder || '',
                visible: el.offsetParent !== null,
            });
        });
        document.querySelectorAll('textarea').forEach(el => {
            out.textareas.push({
                id: el.id || '', name: el.name || '',
                placeholder: el.placeholder || '', visible: el.offsetParent !== null,
            });
        });
        document.querySelectorAll('[contenteditable=true], .ProseMirror, .monaco-editor, .CodeMirror')
            .forEach(el => {
                out.editables.push({
                    tag: el.tagName, cls: (el.className || '').toString().slice(0, 60),
                    id: el.id || '', visible: el.offsetParent !== null,
                });
            });
        document.querySelectorAll('button, a.btn, [role=button]').forEach(el => {
            const t = (el.textContent || '').trim();
            if (t && t.length < 40 && el.offsetParent !== null) out.buttons.push(t);
        });
        out.buttons = out.buttons.slice(0, 60);
        return out;
    }"""
    )


def fill_field(page, selectors, value):
    """Try each selector until one accepts the value."""
    for sel in selectors:
        try:
            el = page.locator(sel).first
            if not el.count():
                continue
            if not el.is_visible():
                continue
            el.click(timeout=4000)
            el.fill(value, timeout=8000)
            return sel
        except Exception:
            continue
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--title", default="FurFund — every rescue animal needs an advocate")
    ap.add_argument("--subtitle", default="An AI fundraising system for PetFinder.my")
    ap.add_argument("--body-file", default="writeup/furfund_writeup.filled.md")
    ap.add_argument("--fill-only", action="store_true")
    ap.add_argument("--headless", action="store_true")
    ap.add_argument("--wait-seconds", type=int, default=900,
                    help="how long to wait for the Kaggle login")
    ap.add_argument("--hold-seconds", type=int, default=1800,
                    help="how long to keep the browser open after filling")
    args = ap.parse_args()

    body = ""
    bf = ROOT / args.body_file
    if bf.exists():
        body = bf.read_text(encoding="utf-8")
        log(f"writeup body: {len(body.split())} words from {bf}")
    else:
        log(f"!! body file not found: {bf}")

    from playwright.sync_api import sync_playwright

    SHOTS.mkdir(exist_ok=True)
    with sync_playwright() as pw:
        ctx = launch(pw, headless=args.headless)
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        page.set_default_timeout(90000)

        log(f">>> opening {WRITEUPS}")
        page.goto(WRITEUPS, wait_until="commit", timeout=90000)
        page.wait_for_timeout(7000)
        dismiss_banner(page)

        # Joining the hackathon needs a live session: clicking "Join
        # Hackathon" while signed out just bounces to the sign-in page. So
        # check the session before every step instead of once at the start.
        for attempt in range(1, 5):
            if not page.url.startswith(WRITEUPS):
                page.goto(WRITEUPS, wait_until="commit", timeout=90000)
                page.wait_for_timeout(6000)
                dismiss_banner(page)

            if not wait_for_login(page, args.wait_seconds):
                ctx.close()
                return 2

            page.wait_for_timeout(2000)
            log(f"\n>>> checking whether the account has joined the hackathon "
                f"(attempt {attempt}) ...")
            if not has_join_button(page):
                log("  already joined.")
                break

            result = join_hackathon(page)
            if result == "need_login":
                log("  >>> Join Hackathon 需要登录：请在浏览器窗口里登录"
                    "（点右上角 Login），登录后我会自动继续。")
                page.wait_for_timeout(3000)
                continue

            page.reload(wait_until="domcontentloaded")
            page.wait_for_timeout(5000)
            if page_state(page).get("onAuthPage"):
                log("  >>> 跳到了登录页：请在浏览器窗口里登录，登录后我会自动继续。")

        # open the editor
        log("\n>>> opening the Writeup editor ...")
        opened = False
        for label in ("New Writeup", "Create Writeup", "Start a writeup"):
            try:
                el = page.get_by_text(label, exact=False).first
                if el.count() and el.is_visible():
                    el.click(timeout=6000)
                    log(f"  clicked '{label}'")
                    opened = True
                    break
            except Exception as e:
                log(f"  '{label}' -> {type(e).__name__}")
        page.wait_for_timeout(6000)
        if not opened:
            log("  !! could not find the 'New Writeup' button -- the page may still "
                "be asking to join the hackathon. Screenshot saved.")
            page.screenshot(path=str(SHOTS / "writeup_no_editor.png"))
            log(f"  page url: {page.url}")
            log("  visible buttons: "
                + json.dumps(describe_editor(page).get("buttons", []),
                             ensure_ascii=False)[:800])
            ctx.close()
            return 3

        info = describe_editor(page)
        print("\n--- editor controls ---")
        print(json.dumps(info, indent=1, ensure_ascii=False)[:3000])
        print("------------------------\n")

        # title / subtitle
        t_sel = fill_field(page, [
            "input[placeholder*='itle' i]", "input[name*='title' i]",
            "input#title", ".writeup-title input", "form input[type=text]",
        ], args.title)
        log(f"  title filled via {t_sel}" if t_sel else "  !! title field not found")

        s_sel = fill_field(page, [
            "input[placeholder*='ubtitle' i]", "input[name*='subtitle' i]",
            "input#subtitle", ".writeup-subtitle input",
        ], args.subtitle)
        log(f"  subtitle filled via {s_sel}" if s_sel else "  !! subtitle field not found")

        # body: a rich-text editor, a markdown textarea, or a plain textarea
        b_sel = fill_field(page, [
            "textarea[name*='ontent' i]", "textarea#content", "textarea",
            "[contenteditable=true]",
        ], body)
        log(f"  body filled via {b_sel}" if b_sel else "  !! body field not found")

        page.wait_for_timeout(2500)
        page.screenshot(path=str(SHOTS / "writeup_filled.png"), full_page=False)
        log("\n>>> screenshot: shots/writeup_filled.png")

        if args.fill_only:
            ctx.close()
            return 0

        log("\n>>> 剩余步骤请在浏览器窗口里完成：")
        log("  1) 在 Project Files 里挂载公开 Notebook：monyzliang/furfund-analysis")
        log("  2) 在 Media Gallery 里上传封面图 writeup/media/cover.png 与截图")
        log("  3) 确认标题/正文无误后点 Submit")
        log(f"\n>>> 浏览器保持打开 {args.hold_seconds // 60} 分钟。")
        time.sleep(args.hold_seconds)
        ctx.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
