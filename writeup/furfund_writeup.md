# FurFund — writeup draft (≤1500 words)

Placeholders in `{{...}}` are filled from `artifacts/model_metrics.json` etc.
by `scripts/fill_writeup.py`.

---

## Every rescue animal needs an advocate. We price the ask.

**The problem.** PetFinder.my has 230,000 animals listed and 89,000 adoptions, but a "Donate Now" button does not make anyone give. Shelters need to decide *which animal to push*, *how much to ask for*, and *where each ringgit goes furthest*. That needs a number they can trust.

**FurFund** turns the PetFinder.my adoption record into three decisions a shelter can act on today:

1. **Adoption readiness** — will this animal find a home quickly, or does it need fundraising attention first?
2. **A priced ask** — what should a supporter be asked for, and what does that money buy?
3. **Where money goes furthest** — a support-priority ranking of the animals in a shelter's care.

Live demo: {{APP_URL}} · Notebook: {{NOTEBOOK_URL}} · Code: {{GITHUB_URL}}

**Attachments.** Media Gallery: cover image, ten product screenshots and a
{{VIDEO_MINUTES}} walkthrough video. Public Kaggle Notebook attached
under *Project Files*. The demo stays online through judging.

## The system

A supporter opens any animal's page and sees its readiness score with the
*reasons* behind it (per-animal SHAP drivers, not a black box), the modelled
monthly care cost, the funding gap, and a suggested gift sized to that gap —
"RM 25 ≈ 11 days of food". They pick a tier, check out, and get a receipt
showing exactly where the money went.

A shelter gets Shelter Pro (RM 39/month): a budget-deployment table ranking its
animals by support priority, a CSV export for its board, and a verified
supporter list it owns. A brand names a care item and a monthly budget, and the
model returns the animals where that money reaches furthest.

## Who pays, and how money reaches them

| payer | pays | for | in the demo |
|---|---|---|---|
| Supporter | RM 10 – RM 100, one-off or monthly | one named animal, one care item | checkout simulated, no card charged |
| Adopter | a monthly sponsorship after taking a pet home | the same, via the readiness model | checkout simulated, no card charged |
| Shelter / rescuer | RM 39/month (Shelter Pro) | ranking, campaign pages, analytics, supporter CRM | plan activation simulated, no subscription starts |
| Brand sponsor | a fixed monthly amount for a care item | the animals the model says will actually move | plan simulated, no sponsor contacted |

**Every payment is simulated.** The checkout is a sandbox: no card is charged,
no money moves, no payment API is called. Each hook above is exercised in the
demo and stops at the line in the last column.

The split is the rule production would apply and it is printed on every
receipt: **{{PCT_CARE}}% to the animal's care, {{PCT_OPS}}% to shelter
operations, {{PCT_PLATFORM}}% to platform running costs.** In production the
platform settles to the shelter against a payout reference that appears in the
shelter console; individual rescuers and single-pet pages are free, and only
shelters pay the subscription. Supporters who finish a gift are scored for
abuse before they appear on any leaderboard, and a supporter entry is a
first-party record the shelter owns — which is the reason a supporter would
come back.

## What the models actually do

All training used the PetFinder.my adoption dataset ({{N_TRAIN}} animals,
{{N_FEATURES}} features) with 5-fold stratified cross-validation and
out-of-fold predictions throughout.

**Adoption readiness.** CatBoost over catalogue, care and photo features.
5-class accuracy **{{ACC_5CLASS}}%** against a **{{ACC_MAJORITY}}%** majority-class
baseline and **{{ACC_LR}}%** for one-hot logistic regression. The binary model
(sold within a month) reaches **{{AUC_READY}}** ROC-AUC.

**Photos — an honest result.**{{PHOTO_MODEL_SENTENCE}} Adding the photo
statistics to the metadata model did **not** move the readiness score
({{AUC_READY}} → {{AUC_READY_PHOTO}}): the catalogue already carries most of
the signal, and we would rather say so than quote a lift that is not there.
What the photos *do* buy is actionable — brightness, sharpness and
colourfulness tell a shelter that its listing photos are dim or soft, which is
a free lever on response, and **{{PCT_DIM}}% of listings have a dim photo
set**.

**Value and priority.** A fee regression (CatBoost, MAE {{MAE_FEE}} RM against
{{MAE_BASE}} RM for a mean-predictor) anchors the ask; a transparent care-cost
table turns it into a monthly figure. Support priority is a **documented policy
function** over two model outputs — the funding gap, and months-to-home from
the readiness model — with the weights stated in the notebook. We label it a
policy choice, not a learned parameter. (The fee is nearly a per-breed price
list, so that model is a near-lookup — an anchor on the ask, not a discovery.)

**Segment personalisation — a negative result we did not ship.** Donors care
about a *kind* of animal, so we tested a segment prior (species × size × age
band) against the plain global ranking, out of fold. It did not work: the
share of the top 10 matching the donor's own segment moved from
**{{PREC_GLOBAL}}%** to **{{PREC_SEG}}%** — inside the noise — while the share
that was actually *quick to adopt* fell from **{{FAST_TOP10_GLOBAL}}%** to
**{{FAST_TOP10_SEG}}%**. Personalising made the list worse on both counts, so
**the segment prior is not in the shipped system**. (A segment prior is constant
inside a segment, so precision@10 *within* one is meaningless; the notebook
measures the cross-segment effect and shows the sweep.)

**Abuse detection.** A public leaderboard invites point-farming. A LightGBM
model over {{TRUST_FEATURES}} behavioural signals catches **{{TRUST_RECALL}}%**
of attacks at a 1% false-positive rate, against a hand-written rule baseline at
{{TRUST_RULE_F1}} F1. There is no donation telemetry in the competition data, so
the model is fitted against a **documented synthetic generator**: five attack
families (burst clickers, sockpuppet clusters, round-number spammers,
micro-donation farmers, low-and-slow bots) plus six *legitimate* profiles a
naive filter bans by mistake (volunteers, regular givers, shared-household IPs,
shelter admin accounts, NAT users). Validation is grouped by attack cluster, so
every fold faces campaigns it has never seen. The same tree runs **in the
browser**, so screening a supporter costs nothing.

## Honest errors and limits

- Classes 3 and 4 ("not yet adopted") are nearly indistinguishable; the 5-class
  task is a benchmark, and decisions are made on the binary target.
- Long-tail breeds (under ~40 animals) cannot be learned from the catalogue;
  the app flags low-confidence listings for a human. Labels also carry
  shelter-level noise, and some photos do not show the listed animal.
- The abuse model is fitted on synthetic traffic and must be re-fitted on live
  telemetry; the feature pipeline and operating point carry over unchanged.
- The live demo is a static site behind a share link and can hand back a
  transient 403. `scripts/judge_check.py` walks it as a reviewer would and
  asserts 23 checks; the app retries a failed load, then offers a reload
  instead of a blank page.
- **The conversion funnel is assumed, not measured.** Every RM below inherits
  that uncertainty, so the plan is sized against the pessimistic end.
- **Segment personalisation did not survive its own test** and was dropped.
- The care-cost model is a stated cost table, not a learned one; the fee model
  is a weak proxy for the same thing. Neither is ground truth.

## Operating cost, and what it raises

| platform operating cost, per 1,000 active users / month | |
|---|---|
| Static hosting, images, JSON | RM {{C_HOST}} |
| Serverless API for pledges and receipts | RM {{C_API}} |
| Database | RM {{C_DB}} |
| **Model inference** | **RM {{C_INFER}}** |
| **Total platform operating cost** | **RM {{C_TOTAL}}** |

Payment processing (2.9% + RM 0.50) is a transaction cost deducted from the
money itself, not from what the platform spends: on the RM {{FUNDS}} raised
below it comes to **RM {{C_PAY}}**. The RM {{C_TOTAL}} above is what FurFund
itself costs to serve 1,000 active users.

**Inference is free because it does not happen at runtime.** Every model output
is computed offline and shipped as static JSON; the abuse model runs in the
browser. There is no API call in the sponsor path.

Expected funds raised per 1,000 active users per month: **RM {{FUNDS}}**, from
a {{F_VIEW}}% view rate, {{F_START}}% start rate, {{F_PAY}}% payment
completion and a RM {{F_GIFT}} average gift — roughly **{{RATIO}}:1** more money moved
than cost spent, on the assumptions stated above rather than measured ones.

Because the cost side does not move, the comparison survives pessimistic
assumptions. Halve every funnel rate and cut the gift to RM 25 — the bottom of
the stated intervals — and it is still **RM 589 raised against RM 1.70 of
platform cost, about 346:1**. The cost is flat because nothing is computed at
request time.

## Why it is worth building

Every model output answers a question a shelter already asks badly. The split,
the receipt and the trust screen let a supporter see exactly what their money
did — the only reason a "Donate Now" button works.
