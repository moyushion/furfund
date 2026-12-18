# Demo video — shot list, voiceover and upload notes

**File to upload:** `demo/furfund_demo.mp4` (H.264, 1440×810, ~2:00, captions burned in)

The recording is automated (`scripts/record_demo.py`): Playwright drives the real
deployed app in Edge, walks the whole sponsor flow, and burns an on-screen
caption into the page at each step — so the video explains itself even without
sound.

---

## Shot list (as recorded)

| # | Time | On screen | Caption |
|---|---|---|---|
| 1 | 0:00 | Home, hero | FurFund — an AI fundraising system for PetFinder.my |
| 2 | 0:08 | Home, stats | Every model output is computed offline — the running site costs nothing to serve |
| 3 | 0:15 | Browse grid + filters | Every listing is scored: adoption readiness, monthly care cost, funding gap |
| 4 | 0:26 | Filter = "Critical need" | Shelters filter by need — the model decides what is worth promoting |
| 5 | 0:33 | Pet detail | One animal, and what the model knows about it |
| 6 | 0:38 | Model card + SHAP drivers | Adoption readiness with per-animal SHAP drivers — the app says *why*, not just what |
| 7 | 0:47 | Funding gap + priority | Funding gap and support priority: where a ringgit goes furthest |
| 8 | 0:54 | Sponsorship tiers | The suggested gift is sized to the modelled monthly care cost |
| 9 | 1:02 | Simulated checkout | **Simulated checkout** — no card is charged and no money moves |
| 10 | 1:10 | Receipt + split bar | Receipt shows the split: 85% care · 10% shelter ops · 5% platform |
| 11 | 1:18 | Community leaderboard | A public leaderboard needs an abuse filter — otherwise it is a scoreboard anyone can farm |
| 12 | 1:26 | Quarantine panel | Five attack families modelled. 93% recall at a 1% false-positive rate, on unseen campaigns |
| 13 | 1:33 | Shelter Pro | **Shelter Pro** — RM 39/month. The model ranks which animal to promote |
| 14 | 1:39 | Budget deployment table | Budget deployment, exportable as CSV for the shelter's own board |
| 15 | 1:45 | Impact & cost | Unit economics: RM 1.70 per 1,000 users per month — inference is free because it is pre-computed |
| 16 | 1:52 | Funnel + model tables | Conversion assumptions are stated with error bars, not invented |
| 17 | 1:58 | My sponsorships + trust check | Even a supporter's own account is screened — **in the browser**, at no cost |
| 18 | 2:04 | End card | FurFund — every rescue animal needs an advocate. We price the ask |

---

## Optional voiceover (if you want to add narration)

> A lonely "Donate Now" button does not make anyone give. FurFund is a fundraising
> system for animal rescues that reads the PetFinder.my adoption record and turns
> it into three decisions a shelter can act on.
>
> Here is an animal we have never met. The model gives it an adoption readiness
> score — and, crucially, tells you *why*, so a shelter worker can trust it.
> Underneath, a support-priority score says where a ringgit of sponsorship goes
> furthest: how much of this animal's monthly care is still unfunded, and how
> long the model expects it to wait.
>
> The suggested gift is not a round number we invented. It is sized to a modelled
> monthly care cost, and the receipt shows exactly where the money goes.
>
> The checkout is simulated — no card is charged, no money moves. In production
> the split would be 85% animal care, 10% shelter operations, 5% platform.
>
> A public leaderboard is a target, so we screen every account: 25 behavioural
> signals, five attack families, 93% recall at a one percent false-positive rate
> — and it all runs in the browser, so screening costs nothing.
>
> Finally, Shelter Pro gives a shelter the same ranking for its own animals, and
> the impact page shows the honest numbers: what it costs per thousand users,
> and what we expect to raise. Everything is computed offline, so the inference
> cost is zero.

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

Live system: <APP_URL>
Notebook:  https://www.kaggle.com/code/monyzliang/furfund-analysis
Code:      https://github.com/moyushion/furfund
```

5. Paste the YouTube link into the Writeup's Media Gallery and, if you like,
into the writeup body — Kaggle transcribes the video, so the transcript becomes
part of the writeup's searchable content.
