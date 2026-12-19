# Demo video — shot list, voiceover and upload notes

**File to upload:** `demo/furfund_demo.mp4` (H.264, 1440×810, **2:13**, captions burned in)

The recording is automated (`scripts/record_demo.py`): Playwright drives the real
deployed app in Edge, walks the whole sponsor flow, and burns an on-screen
caption into the page at each step — so the video explains itself even without
sound. Re-recording is one command:

```bash
python scripts/record_demo.py --base http://127.0.0.1:8899 --out demo
```

---

## What it shows, in order

The captions below are burned into the recording in this order. Every number
they quote comes from the same artefacts the site serves.

| # | Scene | Caption |
|---|---|---|
| 1 | Home, hero | FurFund — an AI fundraising system for PetFinder.my |
| 2 | Home, stats | Every model output is computed **offline** — the running site costs nothing to serve |
| 3 | Browse grid | Every listing is scored: **adoption readiness**, **monthly care cost**, **funding gap** |
| 4 | Search "Persian" | Any listing is findable — the catalogue is searchable by name, breed or state |
| 5 | Filter = "Critical need" | Shelters filter by need — the model decides what is worth promoting |
| 6 | Pet detail | One animal, and what the model knows about it |
| 7 | Model card + SHAP drivers | Adoption readiness with per-animal SHAP drivers — the app says *why*, not just what |
| 8 | Funding gap + priority | Funding gap and support priority: where a ringgit goes furthest |
| 9 | Sponsorship tiers | The suggested gift is sized to the modelled monthly care cost |
| 10 | Simulated checkout | **Simulated checkout** — no card is charged and no money moves |
| 11 | Receipt + split bar | Receipt shows the split: 85% care · 10% shelter ops · 5% platform |
| 12 | Community leaderboard | A public leaderboard needs an abuse filter — otherwise it is a scoreboard anyone can farm |
| 13 | Abuse panel | Five attack families modelled. 93% recall at a 1% false-positive rate, on unseen campaigns |
| 14 | Shelter Pro | **Shelter Pro** — RM 39/month. The model ranks which animal to promote |
| 15 | Budget deployment table | Budget deployment, exportable as CSV for the shelter's own board |
| 16 | Impact & cost | Unit economics: RM 1.70 per 1,000 users per month — inference is free because it is pre-computed |
| 17 | Impact, assumptions | Conversion assumptions are stated with error bars, not invented |
| 18 | Impact, provenance | Every model number in the writeup comes out of the attached notebook |
| 19 | My sponsorships | Even a supporter's own account is screened — **in the browser**, at no cost |
| 20 | Brand sponsor | A brand names a **care item** and a budget — the model returns the animals where that money reaches furthest |
| 21 | Brand sponsor, rebuilt | Unfunded, hard to place, expensive to care for — ranked, with the allocation shown |
| 22 | End card | **FurFund** — every rescue animal needs an advocate. We price the ask |

---

## YouTube upload notes

1. Upload `demo/furfund_demo.mp4` to YouTube.
2. **Visibility must be "Public"** (or "Unlisted" with the link pasted into the
   Writeup) — the demo link has to stay online through judging.
3. Suggested title: `FurFund — AI Fur Good: an AI fundraising system for PetFinder.my`
4. Suggested description:

```
FurFund — a digital fundraising system for animal rescues, built for the
PetFinder.my "AI Fur Good" hackathon.

Every rescue animal needs an advocate. We price the ask.

• Adoption-readiness model (CatBoost, 5-fold CV, out-of-fold predictions)
• Value model that sizes the sponsorship ask
• Support-priority ranking: where a ringgit of sponsorship goes furthest
• Abuse model that keeps the public leaderboard honest — evaluated in the browser
• Every model output pre-computed offline, so runtime inference costs RM 0

Payments in this demo are simulated: no card is charged and no money moves.

Live system: https://furfund-petfinder.app.workbuddy.host/?sharecode=TLXGEQJSQI
Notebook:  https://www.kaggle.com/code/monyzliang/furfund-analysis
Code:      https://github.com/moyushion/furfund
```

5. Uploaded video: **https://youtu.be/wa6Jo3B_l5U** (Public, title "furfund demo").
   Paste it into the Writeup's Media Gallery; it is already in the writeup body
   under *Attachments* — Kaggle transcribes the video, so the transcript becomes
   part of the writeup's searchable content.
