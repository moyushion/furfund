"""Train + evaluate the FurFund abuse (bot) detection model.

Run:  python src/train_trust.py [--out artifacts]
Outputs
  artifacts/trust_model.json      -> lightgbm tree dump, ready for JS inference
  artifacts/trust_eval.json       -> metrics for the notebook / writeup
  artifacts/trust_features.json   -> feature order + metadata
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.common import ARTIFACTS, SEED, ensure_dirs, save_json  # noqa: E402
from src.trust_model import (  # noqa: E402
    FEATURE_NAMES,
    build_dataset,
    generate_accounts,
)


def rule_baseline(X: np.ndarray) -> np.ndarray:
    """A hand-written rule an ops team could deploy without any ML.

    Flag an account when it shows a scripted pattern: donating without ever
    looking at a pet, or an implausible event rate, or a spammy donation mix.
    """
    idx = {f: i for i, f in enumerate(FEATURE_NAMES)}
    score = np.zeros(len(X))
    score += 2.0 * (X[:, idx["frac_donate_without_view"]] > 0.8)
    score += 2.0 * (X[:, idx["events_per_hour"]] > 60)
    score += 1.5 * (X[:, idx["frac_round_amount"]] > 0.8)
    score += 1.5 * (X[:, idx["max_events_per_minute"]] > 25)
    score += 1.5 * (X[:, idx["max_accounts_per_ip"]] > 5)
    score += 1.0 * (X[:, idx["views_per_donation"]] < 0.5)
    return (score >= 3.0).astype(int)


def metric_block(y, p, thr=0.5):
    y = np.asarray(y)
    p = np.asarray(p)
    pred = (p >= thr).astype(int)
    tp = int(((pred == 1) & (y == 1)).sum())
    fp = int(((pred == 1) & (y == 0)).sum())
    fn = int(((pred == 0) & (y == 1)).sum())
    tn = int(((pred == 0) & (y == 0)).sum())
    prec = tp / max(tp + fp, 1)
    rec = tp / max(tp + fn, 1)
    f1 = 2 * prec * rec / max(prec + rec, 1e-9)
    return {
        "accuracy": round((tp + tn) / max(len(y), 1), 4),
        "precision": round(prec, 4),
        "recall": round(rec, 4),
        "f1": round(f1, 4),
        "tp": tp, "fp": fp, "fn": fn, "tn": tn,
    }


def recall_at_fpr(y, p, target_fpr=0.01):
    """Highest recall achievable at a false-positive rate <= target_fpr."""
    y = np.asarray(y)
    p = np.asarray(p)
    order = np.argsort(-p)
    ys = y[order]
    ps = p[order]
    n_neg = max((y == 0).sum(), 1)
    tp = np.cumsum(ys == 1)
    fp = np.cumsum(ys == 0)
    allowed = target_fpr * n_neg
    ok = fp <= allowed
    best = 0.0
    thr = 1.0
    for i in range(len(ys)):
        if ok[i] and tp[i] > best:
            best = tp[i]
            thr = ps[i]
    total_pos = max((y == 1).sum(), 1)
    return {"recall": round(float(best / total_pos), 4), "threshold": round(float(thr), 5),
            "fpr_budget": target_fpr}


def auc(y, p):
    y = np.asarray(y)
    p = np.asarray(p)
    n_pos = max((y == 1).sum(), 1)
    n_neg = max((y == 0).sum(), 1)
    ranks = np.argsort(np.argsort(p)) + 1.0
    # average ranks for ties
    order = np.argsort(p)
    sp = p[order]
    i = 0
    while i < len(sp):
        j = i
        while j + 1 < len(sp) and sp[j + 1] == sp[i]:
            j += 1
        avg = (i + j) / 2.0 + 1.0
        ranks[order[i:j + 1]] = avg
        i = j + 1
    s = ranks[y == 1].sum()
    return float((s - n_pos * (n_pos + 1) / 2) / (n_pos * n_neg))


def pr_auc(y, p):
    y = np.asarray(y)
    p = np.asarray(p)
    order = np.argsort(-p)
    ys = y[order]
    tp = np.cumsum(ys == 1)
    fp = np.cumsum(ys == 0)
    precision = tp / np.maximum(tp + fp, 1)
    recall = tp / max(ys.sum(), 1)
    return float(np.sum(np.diff(np.concatenate([[0.0], recall])) * precision))


def export_lgbm_json(booster, feature_names):
    dump = booster.dump_model()
    trees = []

    def walk(node):
        # lightgbm 4.x dumps "left_child"/"right_child"; older/newer builds
        # use "left"/"right". Accept both.
        if "leaf_value" in node and "split_feature" not in node:
            return {"v": float(node["leaf_value"])}
        left = node.get("left", node.get("left_child"))
        right = node.get("right", node.get("right_child"))
        dl = node.get("default_left", True)
        if isinstance(dl, str):
            dl = dl not in ("0", "false", "False")
        return {
            "f": int(node["split_feature"]),
            "t": float(node["threshold"]),
            "dl": bool(dl),
            "l": walk(left),
            "r": walk(right),
        }

    for t in dump["tree_info"]:
        trees.append(walk(t["tree_structure"]))
    return {
        "feature_names": list(feature_names),
        "objective": dump.get("objective", "binary"),
        "boost_from_average": float(dump.get("boost_from_average", 0.0) or 0.0),
        "trees": trees,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ARTIFACTS))
    ap.add_argument("--seed", type=int, default=SEED)
    args = ap.parse_args()
    out = Path(args.out)
    ensure_dirs(out)

    accounts = generate_accounts(seed=args.seed)
    X, y, groups, kinds, feats = build_dataset(accounts, label_noise=0.02, seed=args.seed)
    print(f"accounts={len(y)}  abusive={int(y.sum())}  rate={y.mean():.3f}")

    from sklearn.model_selection import GroupKFold
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler

    try:
        import lightgbm as lgb
        have_lgb = True
    except Exception:
        have_lgb = False

    gkf = GroupKFold(n_splits=5)          # groups = sybil clusters -> unseen campaigns
    oof = np.zeros(len(y))
    fold_metrics = []
    for tr, te in gkf.split(X, y, groups):
        if have_lgb:
            model = lgb.LGBMClassifier(
                n_estimators=400, learning_rate=0.05, num_leaves=31,
                min_child_samples=20, subsample=0.9, subsample_freq=1,
                colsample_bytree=0.8, reg_lambda=1.0, random_state=args.seed,
                n_jobs=4, verbose=-1,
            )
            model.fit(X[tr], y[tr])
            p = model.predict_proba(X[te])[:, 1]
        else:
            model = make_pipeline(StandardScaler(), LogisticRegression(max_iter=2000, C=1.0))
            model.fit(X[tr], y[tr])
            p = model.predict_proba(X[te])[:, 1]
        oof[te] = p
        fold_metrics.append({
            "fold_roc_auc": round(auc(y[te], p), 4),
            "fold_pr_auc": round(pr_auc(y[te], p), 4),
        })
    print("fold metrics:", fold_metrics)

    # ---- baselines -------------------------------------------------------
    rb = rule_baseline(X)
    baseline = metric_block(y, rb)

    # ---- final model on all data ----------------------------------------
    if have_lgb:
        final = lgb.LGBMClassifier(
            n_estimators=400, learning_rate=0.05, num_leaves=31,
            min_child_samples=20, subsample=0.9, subsample_freq=1,
            colsample_bytree=0.8, reg_lambda=1.0, random_state=args.seed,
            n_jobs=4, verbose=-1,
        )
        final.fit(X, y)
        booster = final.booster_
        imp = sorted(
            [{"feature": f, "gain": float(g), "split": int(s)}
             for f, g, s in zip(feats, booster.feature_importance("gain"), booster.feature_importance("split"))],
            key=lambda d: -d["gain"],
        )
        model_json = export_lgbm_json(booster, feats)
        save_json(out / "trust_model.json", model_json)
        save_json(out / "trust_features.json",
                  {"feature_names": feats, "importance": imp,
                   "n_trees": len(model_json["trees"])})
    else:
        print("!! lightgbm unavailable -> skipping JS export")

    # threshold chosen on OOF: maximise F1 subject to FPR <= 2%
    best = None
    for thr in np.linspace(0.05, 0.95, 91):
        pred = (oof >= thr).astype(int)
        fpr = pred[y == 0].mean()
        if fpr > 0.02:
            continue
        mb = metric_block(y, oof, thr)
        if best is None or mb["f1"] > best["metrics"]["f1"]:
            best = {"threshold": float(thr), "metrics": mb}
    if best is None:
        best = {"threshold": 0.5, "metrics": metric_block(y, oof, 0.5)}
    thr = best["threshold"]

    per_family = {}
    for fam in sorted(set(kinds)):
        m = kinds == fam
        per_family[fam] = {
            "n": int(m.sum()),
            "flag_rate": round(float((oof[m] >= thr).mean()), 4),
            "mean_score": round(float(oof[m].mean()), 4),
        }

    eval_blob = {
        "n_accounts": int(len(y)),
        "n_abusive": int(y.sum()),
        "attack_families": sorted(k for k in set(kinds) if k not in ("human", "captive")),
        "cv": {"scheme": "GroupKFold(5) grouped by attack cluster (unseen campaigns)",
               "folds": fold_metrics},
        "oof_metrics": {
            "roc_auc": round(auc(y, oof), 4),
            "pr_auc": round(pr_auc(y, oof), 4),
            "threshold": round(thr, 4),
            **metric_block(y, oof, thr),
            "recall_at_1pct_fpr": recall_at_fpr(y, oof, 0.01),
            "recall_at_0_5pct_fpr": recall_at_fpr(y, oof, 0.005),
        },
        "rule_baseline": baseline,
        "per_family": per_family,
        "note": ("No real donation telemetry exists in the competition data, so the "
                 "supervisor is fitted on a documented synthetic generator of the five "
                 "attack families; it must be re-fitted on live telemetry in production."),
    }
    save_json(out / "trust_eval.json", eval_blob)
    print(json.dumps(eval_blob["oof_metrics"], indent=2))
    print("rule baseline:", baseline)


if __name__ == "__main__":
    main()
