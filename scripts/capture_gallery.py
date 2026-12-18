"""Capture the Media Gallery screenshots from the running app.

    python scripts/capture_gallery.py --base http://127.0.0.1:8899 --out writeup/media
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

SHOTS = [
    ("01-home", "/#/", 0),
    ("02-browse", "/#/pets", 0),
    ("03-pet-detail", "/#/pets", 1),
    ("04-checkout", "/#/pets", 2),
    ("05-community", "/#/leaderboard", 0),
    ("06-shelter-pro", "/#/shelter", 0),
    ("07-impact-cost", "/#/impact", 0),
    ("08-my-sponsorships", "/#/me", 0),
    ("09-brand-sponsor", "/#/sponsor", 0),
    ("10-pet-passport", "/#/passport", 0),
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8899")
    ap.add_argument("--out", default="writeup/media")
    args = ap.parse_args()

    from playwright.sync_api import sync_playwright

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    base = args.base.rstrip("/")

    with sync_playwright() as pw:
        b = pw.chromium.launch(channel="msedge", headless=True)
        ctx = b.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=2)
        page = ctx.new_page()
        for name, route, mode in SHOTS:
            page.goto(base + route, wait_until="networkidle")
            page.wait_for_timeout(1600)
            if mode == 1:                      # open the first pet
                if page.locator(".pet-card").count():
                    page.locator(".pet-card").first.click()
                    page.wait_for_timeout(1800)
            elif mode == 2:                    # open the checkout on a pet page
                if page.locator(".pet-card").count():
                    page.locator(".pet-card").first.click()
                    page.wait_for_timeout(1800)
                if page.locator("#sponsor-btn").count():
                    page.click("#sponsor-btn")
                    page.wait_for_timeout(1400)
            page.screenshot(path=str(out / f"{name}.png"))
            print("captured", name)
        b.close()
    print("gallery ->", out)


if __name__ == "__main__":
    sys.exit(main())
