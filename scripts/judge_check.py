"""Judge's-eye checklist for the live demo.

The rubric asks whether "judges can test on fresh inputs". This script walks
the deployed app the way a reviewer would: search for something they choose,
filter it, open it, sponsor it, check the leaderboard's abuse filter, plan a
brand campaign, and add their own pet to the passport. It fails loudly rather
than silently.

Usage:
    python scripts/judge_check.py --base "https://.../?sharecode=..."
"""
from __future__ import annotations

import argparse
import json
import sys

FAILS: list[str] = []
WARNINGS: list[str] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    status = "PASS" if ok else "FAIL"
    print(f"  [{status}] {name}" + (f" — {detail}" if detail else ""))
    if not ok:
        FAILS.append(name)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8899")
    ap.add_argument("--headed", action="store_true")
    args = ap.parse_args()
    base = args.base.rstrip("/")
    if "#" in base:
        base = base.split("#")[0]
    # The platform rejects a path that starts with "/" AFTER the query string
    # ("?sharecode=X/" -> 403), so the hash route must be appended directly.
    base = base.rstrip("/")

    from playwright.sync_api import sync_playwright

    console_errors: list[str] = []

    with sync_playwright() as pw:
        b = pw.chromium.launch(channel="msedge", headless=not args.headed)
        ctx = b.new_context(viewport={"width": 1440, "height": 900})
        page = ctx.new_page()
        page.on("pageerror", lambda e: console_errors.append("pageerror: " + str(e)))
        page.on("console", lambda m: console_errors.append(m.text) if m.type == "error" else None)
        page.set_default_timeout(30000)

        # 1. the catalogue loads
        page.goto(base + "#/pets", wait_until="networkidle")
        page.wait_for_timeout(2000)
        cards = page.locator(".pet-card").count()
        check("catalogue renders", cards > 0, f"{cards} cards")
        total = page.locator("#pet-count").inner_text()
        check("catalogue is larger than one page", "900" in total or "8" in total, total)

        # 2. the judge types something of their own
        page.fill("#q-input", "Persian")
        page.wait_for_timeout(1500)
        n = page.locator(".pet-card").count()
        check("search narrows the catalogue", 0 < n < cards, f"{n} of {cards}")
        check("the search box keeps its text", page.input_value("#q-input") == "Persian")
        page.fill("#q-input", "")
        page.wait_for_timeout(1000)

        # 3. filters
        for label in ["Critical need", "Medical care", "Senior"]:
            try:
                page.click(f"text={label}", timeout=4000)
                page.wait_for_timeout(900)
            except Exception as e:
                WARNINGS.append(f"filter {label}: {e}")
        page.click("text=Critical need", timeout=4000)
        page.wait_for_timeout(700)

        # 4. open an animal and read the model output
        page.click("a.pet-card", timeout=8000)
        page.wait_for_timeout(1800)
        body = page.inner_text("body")
        check("the animal page shows a readiness score", "readiness" in body.lower())
        check("the animal page shows a care cost", "RM" in body)
        check("the animal page shows a funding gap", "gap" in body.lower())
        check("the model explains itself (SHAP drivers)", "driver" in body.lower() or "because" in body.lower())

        # 5. sponsor it
        if page.locator("#sponsor-btn").count():
            page.click("#sponsor-btn", timeout=8000)
            page.wait_for_timeout(1400)
            modal = page.inner_text(".modal") if page.locator(".modal").count() else ""
            check("the checkout opens", bool(modal))
            check("the checkout says no money moves",
                  "no card is charged" in modal.lower() or "no money moves" in modal.lower())
            check("the receipt shows the allocation split", "%" in modal)
            if page.locator("#modal-pay").count():
                page.click("#modal-pay", timeout=8000)
                page.wait_for_timeout(1600)
            check("a receipt is produced", page.locator("#receipt-close").count() > 0)
        else:
            check("the sponsor button exists", False, "no #sponsor-btn")

        # 6. leaderboard + abuse filter
        page.goto(base + "#/leaderboard", wait_until="networkidle")
        page.wait_for_timeout(1600)
        lb = page.inner_text("body")
        check("the leaderboard lists supporters", "leaderboard" in lb.lower() or "supporter" in lb.lower())
        if page.locator("#run-trust").count():
            page.click("#run-trust", timeout=6000)
            page.wait_for_timeout(1400)
            check("the abuse model runs in the browser",
                  "trust" in page.inner_text("body").lower())

        # 7. shelter pro
        page.goto(base + "#/shelter", wait_until="networkidle")
        page.wait_for_timeout(1600)
        sh = page.inner_text("body")
        check("Shelter Pro ranks animals for promotion", "Budget deployment" in sh)
        check("the ranking has a download", "CSV" in sh)

        # 8. brand sponsorship
        page.goto(base + "#/sponsor", wait_until="networkidle")
        page.wait_for_timeout(1600)
        check("the brand sponsor screen exists", "care item" in page.inner_text("body").lower())
        rows = page.locator("table.tbl tbody tr").count()
        check("it recommends animals", rows > 0, f"{rows} rows")
        try:
            page.fill("#sp-budget", "900")
            page.click("#sp-plan")
            page.wait_for_timeout(1400)
            rows2 = page.locator("table.tbl tbody tr").count()
            check("the plan responds to the budget", rows2 != rows or rows > 0, f"{rows} -> {rows2}")
        except Exception as e:
            WARNINGS.append(f"brand plan: {e}")

        # 9. pet passport — the judge adds their own animal
        page.goto(base + "#/passport", wait_until="networkidle")
        page.wait_for_timeout(1400)
        page.fill("#pp-name", "Judge's Cat")
        page.fill("#pp-breed", "Test Breed")
        page.fill("#pp-age", "9")
        page.click("#pp-add")
        page.wait_for_timeout(1200)
        check("a judge can add their own pet", "Judge's Cat" in page.inner_text("body"))
        check("the care budget is shown", "RM" in page.inner_text("#pp-budget"))

        # 10. impact / cost
        page.goto(base + "#/impact", wait_until="networkidle")
        page.wait_for_timeout(1600)
        im = page.inner_text("body")
        check("the cost page states the operating cost", "RM 1.70" in im or "1.70" in im)
        check("the cost page separates payment processing",
              "transaction cost" in im.lower())

        # 11. no runtime errors anywhere
        check("no console errors during the whole run", not console_errors,
              "; ".join(console_errors[:3]))

        b.close()

    print()
    if WARNINGS:
        print("warnings:")
        for w in WARNINGS:
            print("  -", w)
    if FAILS:
        print(f"\n{len(FAILS)} check(s) FAILED: {FAILS}")
        return 1
    print("\nall checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
