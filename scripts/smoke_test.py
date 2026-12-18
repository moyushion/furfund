"""Smoke-test the FurFund UI with Playwright: visit every route, capture
screenshots and report any console error."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROUTES = ["/", "/pets", "/leaderboard", "/shelter", "/impact", "/me"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8899")
    ap.add_argument("--out", default="shots")
    ap.add_argument("--channel", default="msedge")
    args = ap.parse_args()

    from playwright.sync_api import sync_playwright

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    base = args.base.rstrip("/")
    errors = []

    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel=args.channel, headless=True)
        ctx = browser.new_context(viewport={"width": 1440, "height": 900})
        page = ctx.new_page()
        page.on("console", lambda m: errors.append(f"[console.{m.type}] {m.text}") if m.type == "error" else None)
        page.on("pageerror", lambda e: errors.append(f"[pageerror] {e}"))

        for r in ROUTES:
            page.goto(base + "/#" + r, wait_until="networkidle")
            page.wait_for_timeout(1400)
            name = r.strip("/").replace("/", "_") or "home"
            page.screenshot(path=str(out / f"{name}.png"), full_page=True)
            print("shot", r)

        # first pet detail
        page.goto(base + "/#/pets", wait_until="networkidle")
        page.wait_for_timeout(1500)
        if page.locator(".pet-card").count():
            page.locator(".pet-card").first.click()
            page.wait_for_timeout(1800)
            page.screenshot(path=str(out / "pet_detail.png"), full_page=True)
            print("shot pet detail")

        # checkout modal
        if page.locator("#sponsor-btn").count():
            page.click("#sponsor-btn")
            page.wait_for_timeout(1200)
            page.screenshot(path=str(out / "checkout.png"))
            print("shot checkout")

        browser.close()

    if errors:
        print("\n--- PAGE ERRORS ---")
        for e in errors[:40]:
            print(" ", e)
        return 1
    print("\nno console errors")
    return 0


if __name__ == "__main__":
    sys.exit(main())
