# FurFund — PetFinder.my "AI Fur Good" hackathon entry

**Every rescue animal needs an advocate. We price the ask.**

FurFund is a working digital fundraising system for animal rescues. It turns the
PetFinder.my adoption dataset into three decisions a shelter can act on:

1. **Adoption readiness** — will this animal find a home quickly?
2. **A priced ask** — what should a supporter be asked for, and what does it buy?
3. **Where money goes furthest** — a support-priority ranking of a shelter's animals.

And it protects the public leaderboard that makes community fundraising work,
with an abuse model that runs entirely in the browser.

The same system serves four payers: a supporter sponsoring one animal, an
adopter sponsoring monthly, a shelter on the Shelter Pro plan (RM 39/month),
and a brand that names a care item and a budget and lets the model pick the
animals where that money reaches furthest.

---

## Quick links

| | |
|---|---|
| Live demo | https://furfund-petfinder.app.workbuddy.host/?sharecode=TLXGEQJSQI |
| Kaggle notebook (analysis + models) | https://www.kaggle.com/code/monyzliang/furfund-analysis |
| Code | https://github.com/moyushion/furfund |
| Kaggle writeup | *(submitted via the competition Writeup editor)* |
| Demo video (2:14, limit 3:00) | https://youtu.be/wa6Jo3B_l5U *(local copy: `demo/furfund_demo.mp4`)* |
| Media Gallery | `writeup/media/` — cover image + 10 product screenshots |

---

## What is in here

```
app/                     the product — static HTML/CSS/JS, no build step
  index.html             app shell
  css/app.css            design tokens, light + dark themes
  js/trust.js            in-browser evaluation of the abuse model (LightGBM tree dump)
  js/data.js             artefact loading + formatting
  js/passport.js         Pet Passport: care log, photo coach, care budget
  js/app.js              router and views (browse, pet detail, leaderboard,
                         Shelter Pro, brand sponsor, Pet Passport, impact &
                         cost, my sponsorships, checkout)
  data/                  pre-computed artefacts (pets.json, meta.json,
                         leaderboard.json, trust_model.json)
  img/                   resized pet photos
src/
  common.py              paths, constants, allocation split
  data_prep.py           feature engineering + photo statistics
  train_tabular.py       M1 readiness · M1b 5-class benchmark · M2 fee · M3 segments
  train_image.py         frozen-backbone probe + fine-tuned CNN (GPU)
  train_trust.py         abuse model: generator, features, LightGBM, evaluation
  trust_model.py         synthetic traffic generator + feature extraction
  build_artifacts.py     produces everything the app ships
notebooks/
  furfund_analysis.ipynb the public Kaggle notebook (end-to-end, reproducible)
scripts/
  make_notebook.py       regenerates the notebook
  run_pipeline.sh        end-to-end training pipeline
  record_demo.py         Playwright demo recorder
  capture_gallery.py     product screenshots for the Media Gallery
  fetch_kernel_artifacts.py  pulls the notebook's artefacts back down
  submit_writeup.py      browser-driven Writeup submission
writeup/
  furfund_writeup.md     the writeup source (placeholders {{...}})
  furfund_writeup.filled.md  the same, with the measured numbers
  media/                 cover image + product screenshots
demo/
  furfund_demo.mp4       the 2:14 walkthrough
```

## Running the app locally

The app is a static site — no build step, no dependencies, no backend.

```bash
cd app
python -m http.server 8000
# then open http://127.0.0.1:8000/
```

Everything the app needs is committed: `app/data/*.json` holds the pre-computed
model outputs and `app/img/` holds the photos. To check the whole thing the way
a reviewer would:

```bash
python scripts/judge_check.py --base http://127.0.0.1:8000
```

That walks the app end to end — search, filter, open an animal, sponsor it,
run the abuse filter, plan a brand campaign, add your own pet — and asserts 23
checks.

## Reproducing the models

```bash
# 1. data
python src/data_prep.py --data /path/to/competition/data --out /path/to/work

# 2. abuse model (CPU, ~2 min)
python src/train_trust.py --out artifacts

# 3. tabular models (CPU, ~10 min)
python src/train_tabular.py --data /path/to/work --out artifacts

# 4. image models (GPU, ~40 min)
python src/train_image.py --data /path/to/work --out artifacts --mode both

# 5. re-run tabular with the OOF image probability stacked in
python src/train_tabular.py --data /path/to/work --out artifacts \
    --image-prob artifacts/image_prob.csv

# 6. build the static artefacts the app ships
python src/build_artifacts.py --data /path/to/work --artifacts artifacts --app app
```

Seeds are fixed (`SEED = 20261217`); every reported number comes from
out-of-fold predictions.

### Checking the notebook without waiting for Kaggle

```bash
python scripts/test_notebook_locally.py notebooks/furfund_analysis.ipynb
```

It reports names that are used but never defined or imported, parses every
cell, and runs the abuse-model generator and feature extraction over 2,300
synthetic accounts. A missing import or an empty-list access shows up in a
second instead of after a half-hour Kaggle run.

## The four models

| model | task | what the product does with it |
|---|---|---|
| CatBoost readiness | P(adopted within a month) | ranks pets, sets months-to-home in the priority formula, and explains itself with SHAP |
| CatBoost 5-class | adoption speed (benchmark) | comparable to the public leaderboard; reported, not used for decisions |
| CatBoost fee regression | predicts adoption fee | anchors the sponsorship ask |
| LightGBM abuse model | bot vs genuine supporter | screens the public leaderboard, in the browser |

## Design decisions worth knowing

- **Nothing is computed at request time.** Every model output is pre-computed
  offline and shipped as static JSON; the abuse model is a tree dump evaluated
  client-side. Inference cost is RM 0, which is most of why the operating cost
  per 1,000 users is about RM 1.70 per month.
- **The abuse model is fitted on synthetic traffic**, because the competition
  ships no donation telemetry. The generator is published in the notebook, the
  validation is grouped by attack campaign, and the legitimate grey-zone
  profiles (volunteers, regular givers, shared-household IPs, shelter admin
  accounts) are modelled too — because those are who a naive filter bans.
- **Payments are simulated.** No card is charged and no payment API is called.
- **The conversion funnel is assumed, not measured**, and the writeup sizes the
  plan against the pessimistic end of those intervals.
- **Segment personalisation failed its own test and was not shipped.** A
  segment prior cannot reorder a segment, so the effect has to be measured
  across segments: the hit-rate moved inside the noise while the share of the
  top 10 that was quick to adopt fell from 14.1% to 8.8%. The feature is not
  in the shipped system, and the notebook shows the full sweep.
- **The photo statistics do not improve the readiness score** (0.746 → 0.743).
  The catalogue already carries most of the signal. What the photos buy is
  actionable — they tell a shelter its listing photos are dim or soft.

## License

MIT for the code. The PetFinder.my adoption dataset is redistributed by
PetFinder.my under its own terms; this repository contains only derived
features and model artefacts.

## Public links

* Code: https://github.com/moyushion/furfund
* Notebook: https://www.kaggle.com/code/monyzliang/furfund-analysis
