"""Record the FurFund demo video with Playwright.

Renders the real deployed app, walks the sponsor flow end to end, and burns an
on-screen caption into the page so the video explains itself (judges may watch
without sound). Output: a webm, converted to mp4 because YouTube will not
accept webm.

    python scripts/record_demo.py --base http://127.0.0.1:8899 --out demo/
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import time
from pathlib import Path

CAPTION_CSS = """
#ff-cap {
  position: fixed; left: 50%; bottom: 38px; transform: translateX(-50%);
  max-width: 78%; z-index: 9999; pointer-events: none;
  background: rgba(8, 16, 30, .82); color: #f4fbf9;
  border: 1px solid rgba(109, 214, 192, .45); border-radius: 14px;
  padding: 12px 20px; font: 600 17px/1.45 "Segoe UI", system-ui, sans-serif;
  text-align: center; letter-spacing: .01em;
  box-shadow: 0 12px 40px rgba(0,0,0,.45);
  opacity: 0; transition: opacity .45s ease;
  backdrop-filter: blur(6px);
}
#ff-cap.show { opacity: 1; }
#ff-cap .k { color: #6fd6c0; font-weight: 800; }
#ff-watermark {
  position: fixed; left: 18px; bottom: 14px; z-index: 9999; pointer-events: none;
  font: 800 12px/1 "Segoe UI", system-ui, sans-serif; letter-spacing: .12em;
  color: rgba(13,90,78,.55); text-transform: uppercase;
}
"""

CAPTION_JS = """
(txt) => {
  let el = document.getElementById('ff-cap');
  if (!el) {
    el = document.createElement('div'); el.id = 'ff-cap';
    document.body.appendChild(el);
  }
  el.innerHTML = txt;
  el.classList.add('show');
}
"""

HIDE_JS = """
() => { const el = document.getElementById('ff-cap'); if (el) el.classList.remove('show'); }
"""


def inject(page):
    page.add_style_tag(content=CAPTION_CSS)
    page.evaluate("""() => {
      if (!document.getElementById('ff-watermark')) {
        const w = document.createElement('div'); w.id = 'ff-watermark';
        w.textContent = 'FurFund · PetFinder.my AI Fur Good';
        document.body.appendChild(w);
      }
    }""")


def say(page, text, hold=2.2):
    page.evaluate(CAPTION_JS, text)
    page.wait_for_timeout(int(hold * 1000))


def hide(page):
    page.evaluate(HIDE_JS)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8899")
    ap.add_argument("--out", default="demo")
    ap.add_argument("--channel", default="msedge")
    ap.add_argument("--slow", type=float, default=1.0, help="slow-motion factor")
    args = ap.parse_args()

    from playwright.sync_api import sync_playwright

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    vdir = out / "raw_video"
    if vdir.exists():
        shutil.rmtree(vdir)

    S = args.slow

    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel=args.channel, headless=False,
                                    args=["--autoplay-policy=no-user-gesture-required",
                                          "--disable-features=Translate"])
        ctx = browser.new_context(
            viewport={"width": 1440, "height": 810},
            record_video_dir=str(vdir),
            record_video_size={"width": 1440, "height": 810},
            color_scheme="light",
            device_scale_factor=1,
        )
        page = ctx.new_page()
        base = args.base.rstrip("/")

        # ---------------------------------------------------------- 1 hero
        page.goto(base + "/#/", wait_until="networkidle")
        page.wait_for_timeout(2500)
        inject(page)
        say(page, "<span class='k'>FurFund</span> — an AI fundraising system for PetFinder.my", 3.0)
        page.mouse.move(720, 400)
        page.mouse.wheel(0, 500)
        page.wait_for_timeout(int(1800 * S))
        page.mouse.wheel(0, -500)
        page.wait_for_timeout(int(800 * S))
        say(page, "Every model output is computed <b>offline</b> — the running site costs nothing to serve.", 3.0)

        # -------------------------------------------------------- 2 browse
        page.goto(base + "/#/pets", wait_until="networkidle")
        page.wait_for_timeout(2200)
        inject(page)
        say(page, "Every listing is scored: <b>adoption readiness</b>, <b>monthly care cost</b>, <b>funding gap</b>.", 3.0)
        page.mouse.move(700, 400)
        page.mouse.wheel(0, 700)
        page.wait_for_timeout(int(2000 * S))
        page.mouse.wheel(0, -700)
        page.wait_for_timeout(int(1200 * S))

        # search interaction -- this is what a judge will try first
        try:
            page.fill("#q-input", "Persian")
            page.wait_for_timeout(1600)
            say(page, "Any listing is findable — the catalogue is searchable by name, breed or state.", 2.8)
            page.fill("#q-input", "")
            page.wait_for_timeout(1200)
        except Exception as e:
            print("search step skipped:", e)

        # filter interaction
        try:
            page.click("text=Critical need", timeout=3000)
            page.wait_for_timeout(1400)
            say(page, "Shelters filter by need — the model decides what is worth promoting.", 2.6)
            page.click("text=Critical need", timeout=3000)
            page.wait_for_timeout(900)
        except Exception as e:
            print("filter step skipped:", e)

        # ------------------------------------------------------ 3 pet page
        page.goto(base + "/#/pets", wait_until="networkidle")
        page.wait_for_timeout(1800)
        page.click(".pet-card", timeout=8000)
        page.wait_for_timeout(2600)
        inject(page)
        say(page, "One animal, and what the model knows about it.", 2.4)
        page.mouse.move(1000, 400)
        page.mouse.wheel(0, 420)
        page.wait_for_timeout(int(1900 * S))
        say(page, "Adoption readiness with <b>per-animal SHAP drivers</b> — the app says <i>why</i>, not just what.", 3.0)
        page.mouse.wheel(0, 420)
        page.wait_for_timeout(int(1800 * S))
        say(page, "Funding gap and support priority: where a ringgit goes furthest.", 3.0)

        # ---------------------------------------------------- 4 tiers + pay
        page.mouse.wheel(0, 400)
        page.wait_for_timeout(1200)
        try:
            page.click(".tier >> nth=1", timeout=4000)
            page.wait_for_timeout(1300)
            say(page, "The suggested gift is sized to the modelled monthly care cost.", 2.8)
        except Exception as e:
            print("tier step skipped:", e)

        try:
            page.click("#monthly-toggle", timeout=4000)
            page.wait_for_timeout(700)
        except Exception:
            pass

        page.click("#sponsor-btn", timeout=8000)
        page.wait_for_timeout(1800)
        say(page, "<b>Simulated checkout</b> — no card is charged and no money moves.", 3.0)
        try:
            page.fill("#co-name", "Aisyah Rahman")
            page.fill("#co-email", "aisyah@example.com")
            page.wait_for_timeout(600)
        except Exception as e:
            print("form step skipped:", e)
        page.click("#modal-pay", timeout=8000)
        page.wait_for_timeout(2200)
        say(page, "Receipt shows the split: <b>85% care · 10% shelter ops · 5% platform</b>.", 3.2)
        page.wait_for_timeout(1200)
        # close the receipt before moving on, otherwise its backdrop keeps the
        # rest of the recording dimmed and swallows the next clicks
        try:
            page.click("#receipt-close", timeout=4000)
        except Exception as e:
            print("receipt close skipped:", e)
        page.wait_for_timeout(900)

        # ------------------------------------------------- 5 leaderboard
        page.goto(base + "/#/leaderboard", wait_until="networkidle")
        page.wait_for_timeout(2200)
        inject(page)
        say(page, "A public leaderboard needs an abuse filter — otherwise it is a scoreboard anyone can farm.", 3.2)
        page.mouse.move(700, 400)
        page.mouse.wheel(0, 520)
        page.wait_for_timeout(int(1800 * S))
        say(page, "Five attack families modelled. <b>93% recall at a 1% false-positive rate</b>, on unseen campaigns.", 3.2)
        page.mouse.wheel(0, -520)
        page.wait_for_timeout(900)

        # -------------------------------------------------- 6 shelter pro
        page.goto(base + "/#/shelter", wait_until="networkidle")
        page.wait_for_timeout(2200)
        inject(page)
        say(page, "<b>Shelter Pro</b> — RM 39/month. The model ranks which animal to promote.", 3.0)
        page.mouse.move(700, 400)
        page.mouse.wheel(0, 560)
        page.wait_for_timeout(int(1900 * S))
        say(page, "Budget deployment, exportable as CSV for the shelter's own board.", 2.8)

        # ------------------------------------------------ 7 impact & cost
        page.goto(base + "/#/impact", wait_until="networkidle")
        page.wait_for_timeout(2200)
        inject(page)
        say(page, "Unit economics: <b>RM 1.70 per 1,000 users per month</b> — inference is free because it is pre-computed.", 3.4)
        page.mouse.move(700, 400)
        page.mouse.wheel(0, 620)
        page.wait_for_timeout(int(2000 * S))
        say(page, "Conversion assumptions are stated with error bars, not invented.", 3.0)
        page.mouse.wheel(0, 620)
        page.wait_for_timeout(int(1800 * S))
        say(page, "Every model number in the writeup comes out of the attached notebook.", 3.0)

        # ------------------------------------------------------- 8 my page
        page.goto(base + "/#/me", wait_until="networkidle")
        page.wait_for_timeout(2000)
        inject(page)
        say(page, "Even a supporter's own account is screened — <b>in the browser</b>, at no cost.", 3.0)
        try:
            page.click("#run-trust", timeout=4000)
            page.wait_for_timeout(1500)
        except Exception as e:
            print("trust step skipped:", e)

        # ------------------------------------------------- 9 brand sponsor
        page.goto(base + "/#/sponsor", wait_until="networkidle")
        page.wait_for_timeout(2200)
        inject(page)
        say(page, "A brand names a <b>care item</b> and a budget — the model returns the animals where that money reaches furthest.", 3.4)
        try:
            page.select_option("#sp-item", "neutering")
            page.wait_for_timeout(1200)
            page.fill("#sp-budget", "1500")
            page.click("#sp-plan")
            page.wait_for_timeout(1800)
            say(page, "Unfunded, hard to place, expensive to care for — ranked, with the allocation shown.", 3.0)
        except Exception as e:
            print("sponsor step skipped:", e)

        # ------------------------------------------------------ 10 end card
        page.goto(base + "/#/", wait_until="networkidle")
        page.wait_for_timeout(2200)
        inject(page)
        say(page, "<span class='k'>FurFund</span> — every rescue animal needs an advocate. We price the ask.", 3.6)

        time.sleep(1.0)
        ctx.close()
        browser.close()

    # find the recorded video
    vids = sorted(vdir.glob("*.webm"), key=lambda p: p.stat().st_mtime)
    if not vids:
        print("NO VIDEO PRODUCED")
        return 1
    webm = vids[-1]
    mp4 = out / "furfund_demo.webm"
    shutil.copy(webm, mp4)
    print("raw:", webm, webm.stat().st_size)

    # convert to mp4 (YouTube will not take webm)
    try:
        import imageio_ffmpeg
        exe = imageio_ffmpeg.get_ffmpeg_exe()
        mp4_out = out / "furfund_demo.mp4"
        cmd = [exe, "-y", "-i", str(mp4), "-c:v", "libx264", "-preset", "medium",
               "-crf", "23", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(mp4_out)]
        subprocess.run(cmd, check=True, capture_output=True)
        print("mp4:", mp4_out, mp4_out.stat().st_size)
        # duration
        outp = subprocess.run([exe, "-i", str(mp4_out)], capture_output=True, text=True).stderr
        for line in outp.splitlines():
            if "Duration" in line:
                print(line.strip())
                break
    except Exception as e:
        print("mp4 conversion skipped:", e)
    return 0


if __name__ == "__main__":
    sys.exit(main())
