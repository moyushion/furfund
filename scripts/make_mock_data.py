"""Generate mock artefacts so the UI can be developed and tested before the
real training run finishes. Values are fake on purpose and clearly marked."""
from __future__ import annotations

import hashlib
import json
import random
from pathlib import Path

APP = Path(__file__).resolve().parents[1] / "app"
FIRST = ["Aisyah", "Nurul", "Aisha", "Farah", "Hafiz", "Daniel", "Wei Ling", "Priya",
         "Siti", "Rajesh", "Amir", "Chong", "Tan Mei", "Ismail", "Kavitha", "Lim"]
LAST = ["Rahman", "Ibrahim", "Omar", "Tan", "Lim", "Wong", "Nair", "Sharma"]
BREEDS = ["Mixed breed", "Labrador Retriever", "Domestic Short Hair", "German Shepherd",
          "Persian", "French Bulldog", "Siamese", "Poodle", "Shiba Inu", "Tabby"]
STATES = ["Kuala Lumpur", "Selangor", "Johor", "Penang", "Perak", "Sabah", "Melaka"]
COLORS = ["Black", "Brown", "White", "Golden", "Cream", "Grey", "Black & White"]
SIZES = ["Small", "Medium", "Large"]
HEALTH = ["Healthy", "Minor injury", "Serious", "Critical"]
NOTES = ["monthly food", "vaccination", "neutering", "deworming", "medical treatment"]

CARETIER = {
    10: "about {days} days of food",
    25: "a deworming course and {days} days of food",
    50: "a vaccination visit, plus {days} days of food",
    100: "a full vet check-up, or {days} days of food",
}


def main():
    rng = random.Random(7)
    (APP / "data").mkdir(parents=True, exist_ok=True)
    (APP / "img").mkdir(parents=True, exist_ok=True)

    pets = []
    for i in range(180):
        pid = f"mock{i:04d}"
        h = int(hashlib.md5(pid.encode()).hexdigest()[:8], 16)
        species = "dog" if h % 2 == 0 else "cat"
        size = SIZES[h % 3]
        age_m = [3, 7, 24, 60][h % 4]
        cost = 35 + (h % 12) * 5
        daily = max(cost / 30.0, 1.0)
        readiness = round(rng.uniform(8, 97), 1)
        raised = round(cost * rng.uniform(0.0, 1.4), 2)
        gap = round(max(0.0, cost - raised), 2)
        priority = round(min(100, max(0, rng.gauss(52, 22))), 1)
        tiers = [{"amount": a, "what": CARETIER[a].format(days=int(a / daily))} for a in (10, 25, 50, 100)]
        pets.append({
            "id": pid,
            "name": f"{FIRST[h % len(FIRST)]} {LAST[(h >> 5) % len(LAST)]}",
            "species": species, "species_label": species.capitalize(),
            "breed": BREEDS[h % len(BREEDS)], "gender": ["Male", "Female", "Mixed"][h % 3],
            "size": size, "age_band": ["baby", "young", "adult", "senior"][min(3, age_m // 24)],
            "age_months": age_m,
            "age_label": f"{age_m//12} yr {age_m%12} mo" if age_m >= 12 else f"{age_m} mo",
            "health": HEALTH[h % 4], "vaccinated": bool(h % 2), "sterilized": bool((h >> 1) % 2),
            "state": STATES[h % len(STATES)], "fee": float(rng.choice([0, 50, 100, 150, 200, 300])),
            "photo_count": rng.randint(1, 6), "photo": "img/placeholder.webp",
            "photos": ["img/placeholder.webp"], "readiness": readiness,
            "p_fast": round(readiness / 100, 4), "predicted_fee": float(rng.choice([80, 150, 250])),
            "care_cost_month": float(cost), "funding_raised": raised, "funding_gap": gap,
            "needs_medical": bool(h % 5 == 0), "senior": age_m >= 84, "baby": age_m <= 12,
            "expected_months": round(0.5 + 5.5 * (1 - readiness / 100), 1),
            "adoption_speed": h % 5, "adoption_speed_label": "Sold within a month",
            "support_priority": priority,
            "priority_reason": "60% of monthly care still unfunded, model expects ~4 months to a home",
            "readiness_reason": "mainly driven by age band, fee, vaccinated",
            "suggested_amount": rng.choice([10, 25, 50]), "tiers": tiers,
            "tierWhat": tiers[1]["what"], "similar": [], "segment": h % 8,
            "shap": [{"f": "age_band", "v": 0.31}, {"f": "fee", "v": -0.18},
                     {"f": "vaccinated", "v": 0.12}, {"f": "health", "v": -0.07}],
            "story": "Longer to a home than most.",
        })
    for i, p in enumerate(pets):
        p["similar"] = [q["id"] for q in pets if q["id"] != p["id"]][:4]

    entries = []
    for i in range(28):
        h = int(hashlib.md5(f"s{i}".encode()).hexdigest()[:8], 16)
        animals = 1 + h % 9
        total = float(animals * (18 + h % 90))
        entries.append({"name": f"{FIRST[h % len(FIRST)]} {LAST[(h >> 5) % len(LAST)]}",
                        "city": STATES[h % len(STATES)], "animals": animals, "gifts": animals,
                        "total": round(total, 2), "trust": round(0.8 + (h % 20) / 100, 3),
                        "verified": True, "rank": i + 1})
    entries.sort(key=lambda e: -e["total"])
    for i, e in enumerate(entries):
        e["rank"] = i + 1

    lb = {"entries": entries, "total_raised": round(sum(e["total"] for e in entries), 2),
          "filtered": {"count": 185, "by_family": {"Burst clicker": 41, "Sockpuppet cluster": 96,
                                                   "Round-number spammer": 22,
                                                   "Micro-donation farmer": 17,
                                                   "Low-and-slow bot": 9}},
          "pet_contributors": {pets[0]["id"]: [{"name": "Test User", "amount": 50, "note": "monthly food"}]}}

    meta = {
        "built_at": "mock",
        "stats": {"n_pets": len(pets), "n_train": 14993, "n_features": 32, "cv_accuracy": 0.4283,
                  "cv_folds": 5, "demo_raised": lb["total_raised"], "n_pets_supported": len(pets),
                  "avg_readiness": 52.0, "cost_per_1000": 1.7},
        "allocation": {"pet_care": 85, "shelter_ops": 10, "platform_fee": 5},
        "shelter_pro_price": 39,
        "cost": {"hosting": 0.0, "api": 0.5, "db": 1.2, "inference": 0.0, "payment": 0.77, "total": 2.47},
        "funnel": {"view_rate": 0.62, "start_rate": 0.115, "pay_rate": 0.68, "avg_gift": 34.5},
        "funds_per_1000": 1465.06,
        "funnel_rows": [{"stage": "Active user visits a pet page", "value": "62%", "ci": "58% – 66%",
                         "source": "assumption, wide interval"},
                        {"stage": "Starts a sponsorship", "value": "11.5% of viewers", "ci": "7% – 16%",
                         "source": "charity funnel benchmark + model-informed prior"},
                        {"stage": "Completes payment", "value": "68%", "ci": "58% – 76%",
                         "source": "assumption, wide interval"},
                        {"stage": "Average gift", "value": "34.50 RM", "ci": "25 – 48 RM",
                         "source": "sized from the modelled monthly care cost"}],
        "model_rows": [
            {"model": "Majority class", "task": "5-class adoption speed", "metric": "accuracy",
             "value": "42.9%", "baseline": "—"},
            {"model": "One-hot logistic regression", "task": "5-class adoption speed", "metric": "accuracy",
             "value": "36.4%", "baseline": "majority class"},
            {"model": "CatBoost (metadata + photo statistics)", "task": "5-class adoption speed",
             "metric": "accuracy", "value": "43.1%", "baseline": "public competition baseline ≈ 42–43%"},
            {"model": "CatBoost readiness model", "task": "P(adopted within a month)", "metric": "ROC-AUC",
             "value": "0.842", "baseline": "0.500 (chance)"},
            {"model": "CatBoost fee regression", "task": "predict adoption fee (RM)", "metric": "MAE",
             "value": "96 RM", "baseline": "121 RM (predict the mean)"},
            {"model": "Segment-priorised ranking", "task": "precision@10 for fast adoption",
             "metric": "precision@10", "value": "47.2%", "baseline": "44.1% (global ranking)"},
            {"model": "LightGBM abuse model", "task": "bot vs genuine supporter", "metric": "recall @ 1% FPR",
             "value": "93%", "baseline": "hand-written rule"}],
        "trust": {"n_features": 25, "n_screened": 2314, "roc_auc": 0.9656, "pr_auc": 0.9416,
                  "recall_at_1pct_fpr": 0.9336,
                  "top_features": [{"feature": f, "gain": g} for f, g in [
                      ("frac_donate_without_view", 312.4), ("events_per_hour", 289.1),
                      ("max_events_per_minute", 201.7), ("max_accounts_per_ip", 188.3),
                      ("amount_cv", 154.9), ("frac_round_amount", 141.2),
                      ("gap_entropy", 118.5), ("views_per_donation", 96.4)]]},
        "metrics": {},
    }

    for name, obj in [("pets.json", {"pets": pets}), ("leaderboard.json", lb), ("meta.json", meta)]:
        with open(APP / "data" / name, "w", encoding="utf-8") as fh:
            json.dump(obj, fh, ensure_ascii=False, separators=(",", ":"))
        print("wrote", APP / "data" / name)

    # a tiny placeholder so the grid is not empty
    try:
        from PIL import Image, ImageDraw
        im = Image.new("RGB", (560, 420), (232, 240, 238))
        d = ImageDraw.Draw(im)
        d.ellipse([190, 110, 370, 300], fill=(200, 222, 216))
        d.text((230, 200), "FurFund", fill=(90, 130, 122))
        im.save(APP / "img" / "placeholder.webp", "WEBP", quality=80)
        print("wrote placeholder")
    except Exception as e:
        print("placeholder skipped:", e)


if __name__ == "__main__":
    main()
