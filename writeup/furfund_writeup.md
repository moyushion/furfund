# FurFund — writeup draft (≤1500 words)

Placeholders in `{{...}}` are filled from `artifacts/model_metrics.json` etc.
by `scripts/fill_writeup.py`.

---

## Every rescue animal needs an advocate. We price the ask.

**The problem.** PetFinder.my has 230,000 animals listed and 89,000 adoptions, but a "Donate Now" button does not make anyone give. Shelters need to decide *which animal to push*, *how much to ask for*, and *where each ringgit goes furthest*. None of that needs a chatbot — it needs a number they can trust.

**FurFund** is a digital fundraising system that turns the PetFinder.my adoption record into three decisions a shelter can act on today:

1. **Adoption readiness** — will this animal find a home quickly, or does it need fundraising attention first?
2. **A priced ask** — what should a supporter be asked for, and what does that money buy?
3. **Where money goes furthest** — a support-priority ranking of the animals in a shelter's care.

Live demo: {{APP_URL}} · Notebook: {{NOTEBOOK_URL}} · Code: {{GITHUB_URL}}

## The system

A supporter opens any animal's page and sees its readiness score with the
*reasons* behind it (per-animal SHAP drivers, not a black box), the modelled
monthly care cost, the remaining funding gap, and a suggested gift sized to
that gap — "RM 25 ≈ 11 days of food". They pick a tier, check out, and get a
receipt showing exactly where the money went.

A shelter gets Shelter Pro (RM 39/month): a budget-deployment table that ranks
its animals by support priority, a CSV export for its board, and a verified
supporter list it owns.

## Who pays, and how money reaches them

| payer | pays | for |
|---|---|---|
| Supporter | RM 10 – RM 100, one-off or monthly | one named animal, one care item at a time |
| Adopter | a monthly sponsorship after taking a pet home | the same, converted by the readiness model |
| Shelter / rescuer | RM 39/month (Shelter Pro) | ranking, campaign pages, analytics, supporter CRM |
| Brand sponsor | a fixed monthly amount for a named campaign | animals the model says will actually move |

**Every payment is simulated.** The checkout is a sandbox: no card is charged,
no money moves, no payment API is called. The split is the rule production
would apply and it is printed on every receipt: **{{PCT_CARE}}% to the animal's
care, {{PCT_OPS}}% to shelter operations, {{PCT_PLATFORM}}% to platform running
costs.** In production the platform settles to the shelter against a payout
reference that appears in the shelter console; individual rescuers and single-pet
pages are free, and only shelters pay the subscription.

## What the models actually do

All training used the PetFinder.my adoption dataset ({{N_TRAIN}} animals,
{{N_FEATURES}} features) with 5-fold stratified cross-validation and
out-of-fold predictions throughout.

**Adoption readiness.** CatBoost over catalogue, care and photo features.
5-class accuracy **{{ACC_5CLASS}}%** against a **{{ACC_MAJORITY}}%** majority-class
baseline and **{{ACC_LR}}%** for one-hot logistic regression — in the range
published for this dataset. The binary model (sold within a month) reaches
**{{AUC_READY}}** ROC-AUC.

**Photos.** A fine-tuned ResNet-18 reaches **{{AUC_IMG}}** ROC-AUC on photos
alone. Hand-crafted photo statistics (brightness, sharpness, colourfulness)
also let us tell shelters *why* a listing underperforms: a dim or soft first
photo is a free lever on response, and {{PCT_DIM}}% of listings have one.

**Value and priority.** A fee regression (CatBoost, MAE {{MAE_FEE}} RM against
{{MAE_BASE}} RM for a mean-predictor) anchors the ask; a transparent care-cost
table turns it into a monthly figure. Support priority is a **documented policy
function** over two model outputs — the funding gap, and months-to-home from
the readiness model — with the weights stated in the notebook. We label it a
policy choice, not a learned parameter.

**Segment personalisation.** Donors care about a *kind* of animal. We tested
whether a segment prior beats a global ranking, measuring precision@10 for
"adopted within a month" out of fold: **{{PREC_SEG}}%** with the segment prior
against **{{PREC_GLOBAL}}%** global. We ship it only because the lift is real,
and the notebook shows the full λ sweep so the number can be judged.

**Abuse detection.** A public leaderboard invites point-farming. A LightGBM
model over {{TRUST_FEATURES}} behavioural signals catches **{{TRUST_RECALL}}%**
of attacks at a 1% false-positive rate, against a hand-written rule baseline at
{{TRUST_RULE_F1}} F1. Because there is no donation telemetry in the competition
data, the model is fitted against a **documented synthetic generator** of five
attack families — burst clickers, sockpuppet clusters, round-number spammers,
micro-donation farmers, low-and-slow bots — plus six *legitimate* profiles
that a naive filter bans by mistake: volunteers, regular givers, shared-household
IPs, shelter admin bulk accounts and NAT users. Validation is grouped by attack
cluster, so every fold faces campaigns it has never seen. The same tree model
runs **in the browser**, so screening a supporter costs nothing.

## Honest errors and limits

- Classes 3 and 4 ("not yet adopted") are nearly indistinguishable; the 5-class
  task is reported as a benchmark, and decisions are made on the binary target.
- Long-tail breeds (under ~40 animals) cannot be learned from the catalogue;
  the app flags low-confidence listings for a human.
- The adoption-speed labels carry shelter-level noise, and some photos do not
  show the listed animal. This is irreducible from this data.
- The abuse model is fitted on synthetic traffic. It must be re-fitted on live
  telemetry; the feature pipeline and the operating point carry over unchanged.
- **The conversion funnel is assumed, not measured.** Every RM in the numbers
  below inherits that uncertainty, so the plan is sized against the pessimistic
  end of the intervals.
- The care-cost model is a stated cost table, not a learned model, and the fee
  model is only a weak proxy for the same thing. Both are cross-checked; neither
  is presented as ground truth.

## Operating cost, and what it raises

| per 1,000 active users / month | |
|---|---|
| Static hosting, images, JSON | RM {{C_HOST}} |
| Serverless API for pledges and receipts | RM {{C_API}} |
| Database | RM {{C_DB}} |
| **Model inference** | **RM {{C_INFER}}** |
| Payment processing | RM {{C_PAY}} |
| **Total** | **RM {{C_TOTAL}}** |

**Inference is free because it does not happen at runtime.** Every model output
is computed offline and shipped as static JSON; the abuse model is evaluated in
the browser. There is no API call in the sponsor path.

Expected funds raised per 1,000 active users per month: **RM {{FUNDS}}**, from
a {{F_VIEW}}% page-view rate, a {{F_START}}% sponsorship-start rate, a
{{F_PAY}}% payment completion rate and a RM {{F_GIFT}} average gift — roughly
**{{RATIO}}:1** more money moved than cost spent, on assumptions stated above
rather than measured.

## Why it is worth building

Every model output answers a question a shelter already asks badly. The
system costs almost nothing to run because nothing is computed while anyone is
looking at it. And the split, the receipt and the trust screen exist so that a
supporter can see exactly what their money did — which is the only reason a
"Donate Now" button starts working.
