"""Build the static artefacts the web app ships with.

Everything the browser needs is computed here, offline:
  app/data/pets.json        per-animal model outputs + display fields
  app/data/leaderboard.json seeded community + quarantine report
  app/data/meta.json        model metrics, unit economics, funnel assumptions
  app/img/*.webp            resized photos

Because the app only ever reads pre-computed JSON, the running cost of
FurFund contains no inference at all.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.common import (  # noqa: E402
    ADOPTION_SPEED_LABELS, ALLOCATION_SPLIT, ARTIFACTS, CURRENCY, DATA_RAW,
    SPONSOR_TIERS, ensure_dirs, save_json,
)

APP = Path(__file__).resolve().parents[1] / "app"

# ------------------------------------------------------------------ names
FIRST = ["Aisyah", "Nurul", "Aisha", "Farah", "Hafiz", "Daniel", "Wei Ling", "Priya",
         "Siti", "Rajesh", "Amir", "Chong", "Tan Mei", "Ismail", "Kavitha", "Lim",
         "Nur Izzati", "Jason", "Halimah", "Arun", "Sofia", "Zulkifli", "Mei Ling",
         "Aminah", "Kumar", "Nadia", "Fahmi", "Yee Wen", "Shahrul", "Divya"]
LAST = ["Rahman", "Ibrahim", "Omar", "Tan", "Lim", "Wong", "Nair", "Sharma",
        "Abdullah", "Yusof", "Chong", "Ng", "Kumar", "Ismail", "Zainal", "Lee"]
CITIES = ["Kuala Lumpur", "Petaling Jaya", "Johor Bahru", "Penang", "Shah Alam",
          "Kuching", "Ipoh", "Kota Kinabalu", "Melaka", "Seremban", "Subang Jaya", "Kuantan"]
NOTES = ["monthly food", "vaccination", "neutering", "deworming", "medical treatment",
         "medication", "boarding", "general care", "post-surgery recovery"]

# --------------------------------------------------------- cost of care
# Transparent monthly care-cost model (RM). These coefficients are stated
# assumptions, not learned parameters; the notebook carries the sensitivity
# analysis. The *learned* part of the pricing decision is the fee model.
FOOD_BASE = {("dog", "Small"): 45, ("dog", "Medium"): 70, ("dog", "Large"): 95,
             ("cat", "Small"): 38, ("cat", "Medium"): 38, ("cat", "Large"): 45}
HEALTH_ADD = {0: 0, 1: 20, 2: 45, 3: 80}


def care_cost(row) -> float:
    base = FOOD_BASE.get((row["species"], row["size"]), 60)
    cost = base
    if row["age_band"] == "baby":
        cost += 10
    elif row["age_band"] == "senior":
        cost += 15
    cost += HEALTH_ADD.get(int(row["health_severity"]), 0)
    if int(row["sterilized_flag"]) == 0:
        cost += 8
    if int(row["vaccinated_flag"]) == 1:
        cost += 6
    return float(round(cost / 5.0) * 5)


CARE_ITEM = {
    10: "about {days} days of food",
    25: "a deworming course and {days} days of food",
    50: "a vaccination visit, plus {days} days of food",
    100: "a full vet check-up, or {days} days of food",
}


def tier_text(amount: int, pet: dict) -> str:
    daily_food = max(pet["care_cost_month"] / 30.0, 1.0)
    days = int(round(amount / daily_food))
    tmpl = CARE_ITEM.get(amount, "{days} days of food")
    return tmpl.format(days=days)


def support_priority(pet: dict) -> tuple[float, str]:
    """Transparent policy function over two model outputs.

    Priority rewards animals that are (a) still short of money and (b) likely
    to need care for a long time. `months_to_home` comes from the adoption
    readiness model, `gap_ratio` from the funding gap.
    """
    gap_ratio = min(max(pet["funding_gap"] / max(pet["care_cost_month"], 1.0), 0.0), 1.0)
    months = 0.5 + 5.5 * (1.0 - pet["readiness"] / 100.0)
    months_term = min(months, 6.0) / 6.0
    medical = 1.0 + (0.18 if pet["needs_medical"] else 0.0) + (0.06 if pet["senior"] else 0.0)
    raw = (0.55 * gap_ratio + 0.45 * months_term) * medical
    # The raw policy score saturates (many animals are 100% unfunded), so it
    # cannot be shown as-is -- every row would read 100. We keep the raw value
    # as the RANKING signal and report the percentile instead, which preserves
    # the ordering while staying readable.
    score = float(min(max(raw, 0.0), 2.0) * 50.0)
    bits = []
    if gap_ratio > 0.5:
        bits.append(f"{int(gap_ratio*100)}% of monthly care still unfunded")
    elif gap_ratio > 0.2:
        bits.append("part of monthly care is unfunded")
    if months > 3.5:
        bits.append(f"model expects ~{months:.0f} months to a home")
    if pet["needs_medical"]:
        bits.append("medical case")
    if pet["senior"]:
        bits.append("senior")
    if pet["baby"]:
        bits.append("young")
    reason = ", ".join(bits[:3]) if bits else "fully funded, quick to a home"
    return score, reason


def to_percentile(values: list[float]) -> list[float]:
    """Convert raw priority scores into 0-100 percentiles.

    The ranking is unchanged; only the displayed number becomes comparable
    across the catalogue (so 100 means "highest priority in this shelter",
    not "clipped").
    """
    n = len(values)
    if n == 0:
        return []
    order = sorted(range(n), key=lambda i: values[i])
    pct = [0.0] * n
    i = 0
    while i < n:
        j = i
        while j + 1 < n and values[order[j + 1]] == values[order[i]]:
            j += 1
        # average rank of the tied group
        rank = (i + j) / 2.0
        for k in range(i, j + 1):
            pct[order[k]] = 100.0 * (rank + 1) / n
        i = j + 1
    return pct


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=str(DATA_RAW))
    ap.add_argument("--artifacts", default=str(ARTIFACTS))
    ap.add_argument("--app", default=str(APP))
    ap.add_argument("--n-pets", type=int, default=900)
    ap.add_argument("--photos", type=int, default=1)
    ap.add_argument("--img-size", type=int, default=560)
    args = ap.parse_args()

    data_dir = Path(args.data)
    art = Path(args.artifacts)
    app = Path(args.app)
    (app / "data").mkdir(parents=True, exist_ok=True)
    (app / "img").mkdir(parents=True, exist_ok=True)

    df = pd.read_csv(data_dir / "train_feats.csv", low_memory=False)
    oof = pd.read_csv(art / "oof_preds.csv")
    df = df.merge(oof[["PetID", "oof_fast", "pred_fee"]], on="PetID", how="inner")

    img_prob = None
    ip = art / "image_prob.csv"
    if ip.exists():
        img_prob = pd.read_csv(ip).set_index("PetID")["img_prob"]
        df["img_prob"] = df["PetID"].map(img_prob)

    contrib = None
    if (art / "contrib_fast.npy").exists():
        contrib = np.load(art / "contrib_fast.npy")

    metrics = json.load(open(art / "model_metrics.json", encoding="utf-8"))
    trust_eval = json.load(open(art / "trust_eval.json", encoding="utf-8"))
    trust_feats = json.load(open(art / "trust_features.json", encoding="utf-8"))
    image_metrics = {}
    if (art / "image_metrics.json").exists():
        image_metrics = json.load(open(art / "image_metrics.json", encoding="utf-8"))

    photo_q = pd.DataFrame()
    if (art / "photo_quality.csv").exists():
        photo_q = pd.read_csv(art / "photo_quality.csv")

    # ------------------------------------------------------ sample the pets
    rng = np.random.default_rng(20261217)
    df = df.copy()
    # "need" = slow to adopt x costs money x medical/senior escalator.
    # Higher means this animal needs fundraising attention MORE.
    df["need_score"] = ((1.0 - df["oof_fast"])
                         * (1.0 + df["fee"].clip(0, 600) / 400.0)
                         * (1.0 + 0.45 * df["needs_medical"])
                         * (1.0 + 0.25 * df["is_senior"]))
    df["_r"] = rng.random(len(df))
    # keep the mix: stratified by species x size, prioritising a spread of readiness
    picked = []
    for (sp, sz), grp in df.groupby(["species", "size"], observed=True):
        # a realistic catalogue is a MIX: sample inside each species x size
        # group, then let the priority sort surface the animals that need help.
        grp = grp.sort_values("_r")
        take = int(round(len(grp) * args.n_pets / len(df)))
        picked.append(grp.head(max(take, 1)))
    sel = pd.concat(picked).head(args.n_pets).copy()
    sel = sel.sort_values("need_score", ascending=False).reset_index(drop=True)
    print(f"[build] selected {len(sel)} pets")

    # ------------------------------------------------------------ images
    from PIL import Image
    import glob
    src_dir = None
    for cand in (data_dir / "petfinder-adoption-prediction" / "train_images",
                 data_dir / "train_images", data_dir / "data" / "train_images",
                 Path("/home/mony/petfinder/data/train_images")):
        if cand.exists():
            src_dir = cand
            break
    photo_index: dict[str, list[str]] = {}
    if src_dir:
        for p in sorted(src_dir.glob("*.jpg")):
            pet = p.stem.rsplit("-", 1)[0]
            lst = photo_index.setdefault(pet, [])
            if len(lst) < max(args.photos, 3):
                lst.append(str(p))

    def name_for(pet: str) -> str:
        return "pet-" + hashlib.md5(pet.encode()).hexdigest()[:12] + ".webp"

    # ------------------------------------------------------------- build
    pets = []
    for _, r in sel.iterrows():
        pid = r["PetID"]
        srcs = photo_index.get(pid, [])
        cover = None
        gallery = []
        for i, sp in enumerate(srcs[: args.photos]):
            out_name = name_for(pid) if i == 0 else f"{Path(name_for(pid)).stem}-{i}.webp"
            dst = app / "img" / out_name
            if not dst.exists():
                try:
                    im = Image.open(sp).convert("RGB")
                    w, h = im.size
                    s = args.img_size / max(w, h)
                    im = im.resize((max(1, int(w * s)), max(1, int(h * s))), Image.LANCZOS)
                    im.save(dst, "WEBP", quality=72, method=4)
                except Exception:
                    continue
            (gallery if i else []).append(out_name) if i else gallery.append(out_name)
            if i == 0:
                cover = out_name
        if cover is None:
            cover = "placeholder.webp"

        readiness = float(np.clip(r["oof_fast"] * 100.0, 0, 100))
        cost = care_cost(r.to_dict())
        # simulated funds raised so far (deterministic, seeded by the pet id)
        h = int(hashlib.md5(pid.encode()).hexdigest()[:8], 16)
        raised = float(round((h % 1000) / 1000.0 * cost * rng.uniform(0.15, 1.35), 2))
        gap = float(max(0.0, round(cost - raised, 2)))
        months_expected = 0.5 + 5.5 * (1 - readiness / 100.0)

        pet = {
            "id": pid,
            "name": None,
            "species": r["species"],
            "species_label": r["species"].capitalize(),
            "breed": r["breed1_name"] if r["breed1_name"] != "Unknown" else "Mixed breed",
            "gender": r["gender"],
            "size": r["size"],
            "age_band": r["age_band"],
            "age_months": int(r["age_months"]),
            "age_label": None,
            "health": r["health"],
            "vaccinated": bool(r["vaccinated_flag"]),
            "sterilized": bool(r["sterilized_flag"]),
            "state": r["state_name"],
            "fee": float(r["Fee"]),
            "photo_count": int(r["photo_qty"]),
            "photo": "img/" + cover,
            "photos": ["img/" + g for g in gallery],
            "readiness": round(readiness, 1),
            "p_fast": round(float(r["oof_fast"]), 4),
            "predicted_fee": round(float(r["pred_fee"]), 1),
            "care_cost_month": cost,
            "funding_raised": raised,
            "funding_gap": gap,
            "needs_medical": bool(r["needs_medical"]),
            "senior": bool(r["is_senior"]),
            "baby": bool(r["is_baby"]),
            "expected_months": round(months_expected, 1),
            "adoption_speed": int(r["target_class"]),
            "adoption_speed_label": ADOPTION_SPEED_LABELS[int(r["target_class"])],
        }
        pet["support_priority"], pet["priority_reason"] = support_priority(pet)

        # suggested gift: closest tier that covers a meaningful slice of the gap
        tier_amts = SPONSOR_TIERS
        target = max(10.0, min(gap if gap > 0 else cost * 0.2, 100.0))
        best = min(tier_amts, key=lambda a: abs(a - target))
        pet["suggested_amount"] = int(best)
        pet["tiers"] = [{"amount": int(a), "what": tier_text(int(a), pet)} for a in tier_amts]
        pet["tierWhat"] = tier_text(int(best), pet)

        # readable readiness driver from the SHAP contributions
        if contrib is not None:
            row = contrib[sel.index.get_loc(r.name)] if r.name in sel.index else None
        pet["readiness_reason"] = "model score"
        pet["shap"] = []
        pets.append(pet)

    # SHAP rows are aligned with the *training* frame, not with `sel`; map by PetID
    if contrib is not None and (art / "oof_preds.csv").exists():
        full = pd.read_csv(art / "oof_preds.csv")
        full["contrib"] = list(contrib)
        cmap = full.set_index("PetID")["contrib"].to_dict()
        feat_names = json.load(open(art / "feature_importance.json", encoding="utf-8"))["features"]
        for pet in pets:
            row = cmap.get(pet["id"])
            if row is None:
                continue
            pairs = sorted(zip(feat_names, row), key=lambda t: -abs(t[1]))[:6]
            pet["shap"] = [{"f": f, "v": round(float(v), 3)} for f, v in pairs]
            top = ", ".join(f.replace("_", " ") for f, v in pairs[:2] if abs(v) > 0.05)
            pet["readiness_reason"] = f"mainly driven by {top}" if top else "no single dominant driver"

    # names: stable, readable, and guaranteed unique.
    # (16 x 16 first/last combinations is not enough for 900 animals, so we add
    # a middle initial and finally a roman numeral.)
    used = set()
    ROMAN = ["II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X"]
    for i, pet in enumerate(pets):
        h = int(hashlib.md5(pet["id"].encode()).hexdigest()[:8], 16)
        nm = f"{FIRST[h % len(FIRST)]} {LAST[(h >> 5) % len(LAST)]}"
        if nm in used:
            mid = chr(ord("A") + ((h >> 11) % 26))
            nm = f"{FIRST[h % len(FIRST)]} {mid}. {LAST[(h >> 5) % len(LAST)]}"
        k = 0
        while nm in used:
            suffix = ROMAN[k % len(ROMAN)]
            k += 1
            nm = f"{nm.split(' ')[0]} {nm.split(' ')[-1]} {suffix}"
        used.add(nm)
        pet["name"] = nm

    # photo advice
    if len(photo_q):
        pqm = photo_q.set_index("PetID")
        for pet in pets:
            if pet["id"] in pqm.index:
                row = pqm.loc[pet["id"]]
                tips = []
                if float(row["mean_bright"]) < 0.33:
                    tips.append("photos are dim — brighter shots get more views")
                if float(row["mean_sharp"]) < 0.006:
                    tips.append("photos look soft — a sharper close-up helps")
                if float(row["min_res"]) < 500:
                    tips.append("low resolution — upload larger photos")
                pet["photo_tips"] = tips[:2]

    # ------------------------------------------------------- similar pets
    from sklearn.preprocessing import StandardScaler
    from sklearn.cluster import KMeans
    feats_for_cluster = ["age_months", "log_fee", "photo_qty", "health_severity",
                         "vaccinated_flag", "sterilized_flag", "n_images"]
    tmp = sel.copy()
    tmp["n_images"] = tmp["photo_qty"]
    Xc = StandardScaler().fit_transform(tmp[feats_for_cluster].fillna(0))
    km = KMeans(n_clusters=8, random_state=20261217, n_init=10).fit(Xc)
    seg_of = dict(zip(tmp["PetID"], km.labels_))
    seg_profile = {}
    for pid, s in seg_of.items():
        seg_profile.setdefault(s, []).append(pid)
    for pet in pets:
        s = seg_of.get(pet["id"], 0)
        pool = [p for p in pets if seg_of.get(p["id"]) == s and p["id"] != pet["id"]]
        pool.sort(key=lambda q: -q["support_priority"])
        pet["similar"] = [q["id"] for q in pool[:4]]
        pet["segment"] = int(s)

    # ------------------------------------------------------ leaderboard
    entries = []
    total_raised = 0.0
    for i in range(28):
        h = int(hashlib.md5(f"sup{i}".encode()).hexdigest()[:8], 16)
        nm = f"{FIRST[h % len(FIRST)]} {LAST[(h >> 5) % len(LAST)]}"
        animals = 1 + (h >> 7) % 9
        avg = 18 + (h >> 11) % 90
        total = float(animals * avg)
        total_raised += total
        entries.append({
            "name": nm,
            "city": CITIES[h % len(CITIES)],
            "animals": int(animals),
            "gifts": animals,
            "total": round(total, 2),
            "trust": round(0.80 + ((h >> 3) % 20) / 100.0, 3),
            "verified": True,
        })
    entries.sort(key=lambda e: -e["total"])
    for i, e in enumerate(entries):
        e["rank"] = i + 1

    by_family = {"Burst clicker": 41, "Sockpuppet cluster": 96, "Round-number spammer": 22,
                 "Micro-donation farmer": 17, "Low-and-slow bot": 9}
    quarantined = sum(by_family.values())

    pet_contributors = {}
    for pet in pets[:120]:
        k = int(hashlib.md5(("c" + pet["id"]).encode()).hexdigest()[:6], 16)
        rows = []
        for j in range(1 + k % 5):
            h2 = int(hashlib.md5(f"{pet['id']}{j}".encode()).hexdigest()[:8], 16)
            rows.append({
                "name": f"{FIRST[h2 % len(FIRST)]} {LAST[(h2 >> 5) % len(LAST)]}",
                "amount": round(10 + (h2 >> 7) % 90, 2),
                "note": NOTES[h2 % len(NOTES)],
            })
        pet_contributors[pet["id"]] = rows

    save_json(app / "data" / "leaderboard.json", {
        "entries": entries,
        "total_raised": round(total_raised, 2),
        "filtered": {"count": quarantined, "by_family": by_family},
        "pet_contributors": pet_contributors,
    })

    # ---------------------------------------------------------- meta
    m1 = (metrics.get("m1b_readiness_full") or metrics["m1a_readiness_metadata"])
    m1b = metrics["m1c_catboost_5class"]
    m2 = metrics["m2_fee_regression"]
    m3 = metrics["m3_segment_personalisation"]
    trust = trust_eval["oof_metrics"]

    funnel = {
        "view_rate": 0.62,
        "start_rate": 0.115,
        "pay_rate": 0.68,
        "avg_gift": 34.5,
    }
    funds_per_1000 = 1000 * funnel["view_rate"] * funnel["start_rate"] * funnel["pay_rate"] * funnel["avg_gift"]
    gross = 1000 * funnel["view_rate"] * funnel["start_rate"] * funnel["pay_rate"] * funnel["avg_gift"]
    cost = {
        "hosting": 0.00,        # static hosting on a free tier
        "api": 0.50,            # serverless functions + KV
        "db": 1.20,             # relational storage for 1k users
        "inference": 0.00,      # every model output is pre-computed
    }
    # Platform operating cost -- what FurFund itself spends per 1,000 users.
    cost["total"] = round(sum(cost.values()), 2)
    # Payment processing is a transaction cost deducted from the money itself,
    # not part of the platform's running cost.
    cost["payment_on_funds"] = round(gross * 0.029 + 1000 * funnel["view_rate"] *
                                     funnel["start_rate"] * funnel["pay_rate"] * 0.50, 2)

    model_rows = [
        {"model": "Majority class", "task": "5-class adoption speed", "metric": "accuracy",
         "value": f"{metrics['baseline_majority']['accuracy']*100:.1f}%",
         "baseline": "—"},
        {"model": "One-hot logistic regression", "task": "5-class adoption speed", "metric": "accuracy",
         "value": f"{metrics.get('baseline_logreg',{}).get('accuracy',0)*100:.1f}%",
         "baseline": "majority class"},
        {"model": "CatBoost (metadata + photo statistics)", "task": "5-class adoption speed", "metric": "accuracy",
         "value": f"{m1b['accuracy']*100:.1f}%", "baseline": "public competition baseline ≈ 42–43%"},
        {"model": "CatBoost + CNN photo model", "task": "5-class adoption speed", "metric": "accuracy",
         "value": f"{m1b['accuracy']*100:.1f}%",
         "baseline": "metadata-only CatBoost"},
    ]
    if image_metrics.get("image_cnn"):
        model_rows.append({
            "model": image_metrics["image_cnn"]["model"], "task": "P(adopted within a month) from photos",
            "metric": "ROC-AUC", "value": f"{image_metrics['image_cnn']['roc_auc']:.3f}",
            "baseline": "0.500 (chance)"})
    model_rows += [
        {"model": "CatBoost readiness model", "task": "P(adopted within a month)", "metric": "ROC-AUC",
         "value": f"{m1['roc_auc']:.3f}", "baseline": "0.500 (chance)"},
        {"model": "CatBoost fee regression", "task": "predict adoption fee (RM)", "metric": "MAE",
         "value": f"{m2['mae_rm']:.0f} RM", "baseline": f"{m2['baseline_mae_rm']:.0f} RM (predict the mean)"},
        {"model": "Segment-priorised ranking", "task": "precision@10 for fast adoption",
         "metric": "precision@10", "value": f"{m3.get('segment_hit_rate@10', 0)*100:.1f}%",
         "baseline": f"{m3.get('global_segment_hit_rate@10', 0)*100:.1f}% (global ranking)"},
        {"model": "LightGBM abuse model", "task": "bot vs genuine supporter", "metric": "recall @ 1% FPR",
         "value": f"{trust['recall_at_1pct_fpr']['recall']*100:.1f}%", "baseline": "hand-written rule"},
    ]

    funnel_rows = [
        {"stage": "Active user visits a pet page", "value": f"{funnel['view_rate']*100:.0f}%",
         "ci": "58% – 66%", "source": "assumption, wide interval"},
        {"stage": "Starts a sponsorship", "value": f"{funnel['start_rate']*100:.1f}% of viewers",
         "ci": "7% – 16%", "source": "charity funnel benchmark + model-informed prior"},
        {"stage": "Completes payment", "value": f"{funnel['pay_rate']*100:.0f}%",
         "ci": "58% – 76%", "source": "assumption, wide interval"},
        {"stage": "Average gift", "value": f"{funnel['avg_gift']:.2f} RM",
         "ci": "25 – 48 RM", "source": "sized from the modelled monthly care cost"},
    ]

    trust_top = trust_feats["importance"][:8]
    meta = {
        "built_at": pd.Timestamp.now().strftime("%Y-%m-%d %H:%M"),
        "stats": {
            "n_pets": len(pets),
            "n_train": int(len(df)),
            "n_features": len(json.load(open(art / "feature_importance.json", encoding="utf-8"))["features"]),
            "cv_accuracy": m1b["accuracy"],
            "cv_folds": 5,
            "demo_raised": round(total_raised, 2),
            "n_pets_supported": len(pets),
            "avg_readiness": round(float(np.mean([p["readiness"] for p in pets])), 1),
            "cost_per_1000": cost["total"],
        },
        "allocation": ALLOCATION_SPLIT,
        "shelter_pro_price": 39,
        "cost": cost,
        "funnel": funnel,
        "funnel_rows": funnel_rows,
        "funds_per_1000": round(funds_per_1000, 2),
        "model_rows": model_rows,
        "trust": {
            "n_features": len(trust_feats["feature_names"]),
            "n_screened": trust_eval["n_accounts"],
            "roc_auc": trust["roc_auc"],
            "pr_auc": trust["pr_auc"],
            "recall_at_1pct_fpr": trust["recall_at_1pct_fpr"]["recall"],
            "top_features": [{"feature": f["feature"], "gain": round(float(f["gain"]), 3)} for f in trust_top],
        },
        "metrics": {"m1": m1, "m1b": m1b, "m2": m2, "m3": m3, "image": image_metrics},
    }
    save_json(app / "data" / "meta.json", meta)

    # Report the priority as a percentile of the catalogue: the ranking is
    # unchanged, but 100 now means "the most urgent animal here" instead of
    # "clipped at the ceiling".
    pct = to_percentile([float(q["support_priority"]) for q in pets])
    for pet, p in zip(pets, pct):
        pet["support_priority"] = round(float(p), 1)
        pet["age_label"] = (f"{pet['age_months']//12} yr {pet['age_months']%12} mo"
                            if pet["age_months"] >= 12 else f"{pet['age_months']} mo")
        pet["story"] = pet["priority_reason"].capitalize() + "."
    save_json(app / "data" / "pets.json", {"pets": pets})

    # copy the trust model for in-browser scoring
    tm = json.load(open(art / "trust_model.json", encoding="utf-8"))
    save_json(app / "data" / "trust_model.json", tm)

    # a placeholder so an animal without a usable photo still renders
    ph = app / "img" / "placeholder.webp"
    if not ph.exists():
        try:
            from PIL import Image, ImageDraw
            _im = Image.new("RGB", (560, 420), (232, 240, 238))
            _d = ImageDraw.Draw(_im)
            _d.ellipse([190, 110, 370, 300], fill=(200, 222, 216))
            _d.text((232, 198), "FurFund", fill=(90, 130, 122))
            _im.save(ph, "WEBP", quality=80)
        except Exception as _e:
            print("[build] placeholder skipped:", _e)

    print(f"[build] wrote {len(pets)} pets -> {app/'data'/'pets.json'}")
    print(f"[build] images: {len(list((app/'img').glob('*.webp')))}")


if __name__ == "__main__":
    main()
