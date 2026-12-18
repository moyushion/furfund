"""FurFund tabular models.

M1a Adoption-readiness, metadata only        -> the benchmark every arm is judged against
M1b Adoption-readiness, metadata + photos     -> the model the product uses
M1c 5-class adoption speed (benchmark)        -> comparable to the public leaderboard
M2  Adoption-fee regression                   -> anchors the sponsorship ask
M3  Segment-personalised ranking              -> does a segment prior beat a global ranking?

Everything is validated with StratifiedKFold(5) and the out-of-fold predictions
are saved, so the notebook, the writeup and the web app all quote the same
numbers.
"""
from __future__ import annotations

import argparse
import json
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.common import SEED, ensure_dirs, save_json  # noqa: E402

warnings.filterwarnings("ignore")

META_CAT = [
    "species", "breed1_name", "breed2_name", "breed1_species", "is_mixed_breed",
    "has_breed2", "same_breed", "gender", "size", "fur_length", "vaccinated",
    "dewormed", "sterilized", "health", "age_band", "color1_name", "color2_name",
    "state_name", "is_baby", "is_senior", "vaccinated_flag", "sterilized_flag",
    "dewormed_flag", "needs_medical", "care_ready", "fee_zero", "has_video",
    "desc_has_vaccine", "desc_has_neuter", "desc_has_free", "desc_has_vet",
    "has_description", "is_named",
]
META_NUM = [
    "age_months", "fee", "log_fee", "quantity", "photo_qty", "video_qty",
    "desc_len", "desc_words", "desc_exclaims", "health_severity",
]
PHOTO_NUM = [
    "img_bright", "img_sat", "img_contrast", "img_sharp", "img_colorfulness",
    "img_aspect", "n_images", "has_photo_stats",
]
META_FEATS = META_CAT + META_NUM
FULL_FEATS = META_FEATS + PHOTO_NUM


def load_frame(path: Path) -> pd.DataFrame:
    fp = path / "train_feats.csv"
    if not fp.exists():
        raise SystemExit(f"missing {fp} — run src/data_prep.py first")
    df = pd.read_csv(fp, low_memory=False)
    df["desc_words"] = df["desc_words"].fillna(0.0)
    df["desc_len"] = df["desc_len"].fillna(0.0)
    df["desc_exclaims"] = df["desc_exclaims"].fillna(0.0)
    df["photo_qty"] = df["photo_qty"].fillna(0.0)
    df["video_qty"] = df["video_qty"].fillna(0.0)
    df["quantity"] = df["quantity"].fillna(1.0)
    for c in PHOTO_NUM:
        if c not in df.columns:
            df[c] = 0.0
    df["has_photo_stats"] = df["n_images"].notna().astype(int)
    df["n_images"] = df["n_images"].fillna(0.0)
    for c in ["img_bright", "img_sat", "img_contrast", "img_sharp",
              "img_colorfulness", "img_aspect"]:
        df[c] = df[c].fillna(df[c].median() if df[c].notna().any() else 0.0)
    return df


def catboost_binary(X, y, cat_idx, seed=SEED, n=1500, **kw):
    from catboost import CatBoostClassifier
    p = dict(iterations=n, learning_rate=0.05, depth=6, l2_leaf_reg=3.0,
             loss_function="Logloss", eval_metric="Logloss", random_seed=seed,
             verbose=0, allow_writing_files=False, thread_count=4)
    p.update(kw)
    m = CatBoostClassifier(**p)
    m.fit(X, y, cat_features=cat_idx)
    return m


def catboost_multi(X, y, cat_idx, seed=SEED, n=2000, **kw):
    from catboost import CatBoostClassifier
    p = dict(iterations=n, learning_rate=0.05, depth=6, l2_leaf_reg=3.0,
             loss_function="MultiClass", eval_metric="MultiClass", random_seed=seed,
             verbose=0, allow_writing_files=False, thread_count=4)
    p.update(kw)
    m = CatBoostClassifier(**p)
    m.fit(X, y, cat_features=cat_idx)
    return m


def auc(y, p):
    from sklearn.metrics import roc_auc_score
    return float(roc_auc_score(y, p))


def metrics_binary(y, p, thr=0.5):
    from sklearn.metrics import (accuracy_score, average_precision_score, f1_score,
                                 log_loss, precision_score, recall_score, roc_auc_score)
    pred = (p >= thr).astype(int)
    return {
        "roc_auc": round(float(roc_auc_score(y, p)), 4),
        "pr_auc": round(float(average_precision_score(y, p)), 4),
        "log_loss": round(float(log_loss(y, p, labels=[0, 1])), 4),
        "accuracy": round(float(accuracy_score(y, pred)), 4),
        "precision": round(float(precision_score(y, pred, zero_division=0)), 4),
        "recall": round(float(recall_score(y, pred, zero_division=0)), 4),
        "f1": round(float(f1_score(y, pred, zero_division=0)), 4),
    }


def metrics_multi(y, p):
    from sklearn.metrics import accuracy_score, confusion_matrix, f1_score, log_loss
    pred = p.argmax(axis=1)
    return {
        "accuracy": round(float(accuracy_score(y, pred)), 4),
        "macro_f1": round(float(f1_score(y, pred, average="macro")), 4),
        "log_loss": round(float(log_loss(y, p, labels=list(range(5)))), 4),
        "confusion_matrix": confusion_matrix(y, pred).tolist(),
    }


def add_rescuer_encoding(df: pd.DataFrame, y: np.ndarray, folds) -> pd.DataFrame:
    """Out-of-fold target encoding of RescuerID (some rescuers place animals
    far faster than others) plus a plain count. No leakage: a row's encoding
    never uses its own fold's labels."""
    out = df.copy()
    rate = np.zeros(len(df))
    count = df["RescuerID"].map(df["RescuerID"].value_counts()).astype(float).values
    for tr, te in folds:
        m = pd.DataFrame({"r": df["RescuerID"].values[tr], "y": y[tr]}).groupby("r")["y"].mean()
        keys = df["RescuerID"].values[te]
        rate[te] = np.array([m.get(k, y[tr].mean()) for k in keys], dtype=float)
    out["rescuer_fast_rate"] = rate
    out["rescuer_n_listings"] = count
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="/home/mony/petfinder/work")
    ap.add_argument("--out", default="/home/mony/petfinder/artifacts")
    ap.add_argument("--folds", type=int, default=5)
    ap.add_argument("--image-prob", default="")
    ap.add_argument("--iters", type=int, default=2000)
    ap.add_argument("--reuse", action="store_true",
                    help="reuse cached out-of-fold predictions where they exist")
    args = ap.parse_args()

    data_dir = Path(args.data)
    out = Path(args.out)
    ensure_dirs(out)

    df = load_frame(data_dir)
    print(f"[data] {df.shape[0]} animals, {df.shape[1]} raw columns", flush=True)

    from sklearn.model_selection import StratifiedKFold
    skf = StratifiedKFold(n_splits=args.folds, shuffle=True, random_state=SEED)
    y_fast = df["target_fast"].values
    y_cls = df["target_class"].values
    folds = list(skf.split(df, y_fast))

    df = add_rescuer_encoding(df, y_fast, folds)
    results = {}

    # ---------------------------------------------------------- baselines
    maj = int(np.bincount(y_cls).argmax())
    results["baseline_majority"] = {
        "model": "majority class", "task": "5-class adoption speed",
        "accuracy": round(float((y_cls == maj).mean()), 4),
        "note": f"always predicts class {maj}",
    }
    try:
        from sklearn.linear_model import LogisticRegression
        from sklearn.compose import ColumnTransformer
        from sklearn.preprocessing import OneHotEncoder
        from sklearn.pipeline import make_pipeline
        from sklearn.impute import SimpleImputer
        pre = ColumnTransformer([
            ("cat", make_pipeline(SimpleImputer(strategy="most_frequent"),
                                  OneHotEncoder(handle_unknown="ignore", min_frequency=3)), META_CAT),
            ("num", SimpleImputer(strategy="median"), META_NUM),
        ])
        oof_lr = np.zeros((len(y_cls), 5))
        for tr, te in skf.split(df, y_cls):
            lr = make_pipeline(pre, LogisticRegression(max_iter=3000, C=0.5))
            lr.fit(df[META_CAT + META_NUM].iloc[tr], y_cls[tr])
            oof_lr[te] = lr.predict_proba(df[META_CAT + META_NUM].iloc[te])
        results["baseline_logreg"] = {"model": "one-hot logistic regression",
                                      "task": "5-class adoption speed",
                                      **metrics_multi(y_cls, oof_lr)}
        print("[base] logreg", results["baseline_logreg"]["accuracy"], flush=True)
    except Exception as e:  # pragma: no cover
        print("[warn] logistic baseline failed:", e)

    # ------------------------------------------------- M1c 5-class CatBoost
    feats_c = META_FEATS + ["rescuer_fast_rate", "rescuer_n_listings"]
    Xc = df[feats_c].copy()
    for c in META_CAT:
        Xc[c] = Xc[c].astype(str)
    cat_idx_c = [feats_c.index(c) for c in META_CAT]
    fold_acc = []
    cache = out / "oof_cls.npy"
    if args.reuse and cache.exists():
        oof_cls = np.load(cache)
        print("[M1c] reused cached predictions", flush=True)
    else:
        oof_cls = np.zeros((len(y_cls), 5))
        fold_acc = []
        for k, (tr, te) in enumerate(skf.split(Xc, y_cls)):
            m = catboost_multi(Xc.iloc[tr], y_cls[tr], cat_idx_c, n=args.iters)
            oof_cls[te] = m.predict_proba(Xc.iloc[te])
            fold_acc.append(float((oof_cls[te].argmax(1) == y_cls[te]).mean()))
            print(f"  M1c fold {k+1}/{len(folds)} done", flush=True)
        np.save(cache, oof_cls)
    results["m1c_catboost_5class"] = {
        "model": "CatBoost (metadata + rescuer encoding)", "task": "5-class adoption speed",
        **metrics_multi(y_cls, oof_cls),
        "fold_accuracy": [round(a, 4) for a in fold_acc],
    }
    print("[M1c]", results["m1c_catboost_5class"]["accuracy"],
          results["m1c_catboost_5class"]["macro_f1"], flush=True)

    # -------------------------------------------- M1a readiness, metadata only
    cache = out / "oof_meta.npy"
    if args.reuse and cache.exists():
        oof_meta = np.load(cache)
        print("[M1a] reused cached predictions", flush=True)
    else:
        oof_meta = np.zeros(len(y_fast))
        for k, (tr, te) in enumerate(folds):
            m = catboost_binary(Xc.iloc[tr], y_fast[tr], cat_idx_c, n=args.iters)
            oof_meta[te] = m.predict_proba(Xc.iloc[te])[:, 1]
            print(f"  M1a fold {k+1}/{len(folds)} done", flush=True)
        np.save(cache, oof_meta)
    results["m1a_readiness_metadata"] = {
        "model": "CatBoost, metadata only", "task": "P(adopted within a month)",
        **metrics_binary(y_fast, oof_meta),
    }
    print("[M1a]", results["m1a_readiness_metadata"], flush=True)

    # ------------------------------- M1b readiness, metadata + photo statistics
    feats_f = list(FULL_FEATS) + ["rescuer_fast_rate", "rescuer_n_listings"]
    Xf = df[feats_f].copy()
    for c in META_CAT:
        Xf[c] = Xf[c].astype(str)
    cat_idx_f = [feats_f.index(c) for c in META_CAT]

    if args.image_prob and Path(args.image_prob).exists():
        ip = pd.read_csv(args.image_prob)
        df = df.merge(ip, on="PetID", how="left")
        df["img_prob"] = df["img_prob"].fillna(df["img_prob"].median())
        Xf = df[feats_f + ["img_prob"]].copy()
        for c in META_CAT:
            Xf[c] = Xf[c].astype(str)
        cat_idx_f = [feats_f.index(c) for c in META_CAT]
        print("[data] stacked the OOF image probability", flush=True)

    fold_auc = []
    cache = out / "oof_fast.npy"
    if args.reuse and cache.exists():
        oof_fast = np.load(cache)
        print("[M1b] reused cached predictions", flush=True)
    else:
        oof_fast = np.zeros(len(y_fast))
        fold_auc = []
        for k, (tr, te) in enumerate(folds):
            m = catboost_binary(Xf.iloc[tr], y_fast[tr], cat_idx_f, n=args.iters)
            oof_fast[te] = m.predict_proba(Xf.iloc[te])[:, 1]
            fold_auc.append(round(auc(y_fast[te], oof_fast[te]), 4))
            print(f"  M1b fold {k+1}/{len(folds)} done  auc={fold_auc[-1]}", flush=True)
        np.save(cache, oof_fast)
    results["m1b_readiness_full"] = {
        "model": "CatBoost, metadata + photo statistics + rescuer encoding"
                 + (" + CNN" if args.image_prob else ""),
        "task": "P(adopted within a month)",
        **metrics_binary(y_fast, oof_fast),
        "fold_roc_auc": fold_auc,
    }
    print("[M1b]", results["m1b_readiness_full"], flush=True)

    # SHAP from the full-data model (per-animal explanations for the app)
    full = catboost_binary(Xf, y_fast, cat_idx_f, n=args.iters)
    from catboost import Pool
    pool = Pool(Xf, cat_features=cat_idx_f)
    shap = full.get_feature_importance(data=pool, type="ShapValues")
    shap = np.asarray(shap)
    if shap.ndim == 3:          # some catboost versions return (models, n, k)
        shap = shap[-1]
    contrib = shap[:, :-1]
    imp = pd.DataFrame({"feature": feats_f, "gain": full.feature_importances_.astype(float)})
    imp = imp.sort_values("gain", ascending=False).reset_index(drop=True)
    print("[M1b] top features:\n", imp.head(10).to_string(index=False), flush=True)

    # ------------------------------------------------------ M2 fee model
    from catboost import CatBoostRegressor
    from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
    y_fee = np.log1p(df["Fee"].values.astype(float))
    oof_fee = np.zeros(len(y_fee))
    for k, (tr, te) in enumerate(folds):
        mr = CatBoostRegressor(iterations=args.iters, learning_rate=0.05, depth=6, l2_leaf_reg=3.0,
                               loss_function="RMSE", random_seed=SEED, verbose=0,
                               allow_writing_files=False, thread_count=4)
        mr.fit(Xf.iloc[tr], y_fee[tr], cat_features=cat_idx_f)
        oof_fee[te] = mr.predict(Xf.iloc[te])
        print(f"  M2 fold {k+1}/{len(folds)} done", flush=True)
    pred_fee = np.expm1(oof_fee)
    true_fee = df["Fee"].values.astype(float)
    base = np.full_like(true_fee, true_fee.mean())
    results["m2_fee_regression"] = {
        "model": "CatBoost regressor", "task": "log1p(adoption fee)",
        "mae_rm": round(float(mean_absolute_error(true_fee, pred_fee)), 2),
        "rmse_rm": round(float(np.sqrt(mean_squared_error(true_fee, pred_fee))), 2),
        "r2": round(float(r2_score(true_fee, pred_fee)), 4),
        "baseline_mae_rm": round(float(mean_absolute_error(true_fee, base)), 2),
        "baseline_r2": 0.0,
        "note": "baseline = predict the mean fee for every animal",
    }
    print("[M2 ]", results["m2_fee_regression"], flush=True)

    # ---------------------------------- M3 segment-personalised ranking
    seg_key = list(zip(df["species"], df["size"], df["age_band"]))
    seg_oof = np.zeros(len(df))
    for tr, te in folds:
        rates = (pd.DataFrame({"k": [seg_key[i] for i in tr], "y": y_fast[tr]})
                 .groupby("k")["y"].mean())
        seg_oof[te] = [rates.get(k, y_fast[tr].mean()) for k in [seg_key[i] for i in te]]

    # ---- M3, measured the way personalisation actually works.
    # A donor has a preference (species x size x age band). The system ranks the
    # WHOLE catalogue and the donor only cares about the pets in their segment.
    # A segment prior is constant inside a segment, so it cannot reorder a
    # segment -- it can only move whole segments up the global list. So we
    # measure: of the top 10 the system shows, how many are in the donor's
    # segment? (precision@10 for the donor's segment, averaged over segments)
    seg_arr = np.array([str(k) for k in seg_key])
    uniq_seg = sorted(set(seg_arr))
    seg_hit_rate = {u: float(y_fast[seg_arr == u].mean()) for u in uniq_seg}

    rows = []
    for lam in [0.0, 0.25, 0.5, 0.75, 1.0, 1.5, 2.0, 3.0]:
        score = oof_fast + lam * seg_oof
        order = np.argsort(-score)[:10]
        hits = []
        fast_hits = []
        for u in uniq_seg:
            n_in_seg = max(int((seg_arr == u).sum()), 1)
            hits.append(float((seg_arr[order] == u).sum()) / min(10, n_in_seg))
            fast_hits.append(float(y_fast[order][seg_arr[order] == u].mean())
                             if (seg_arr[order] == u).any() else 0.0)
        rows.append({"lambda": lam,
                     "segment_hit_rate@10": float(np.mean(hits)),
                     "fast_rate_in_top10": float(np.mean(fast_hits))})
    res = pd.DataFrame(rows)
    global_p = float(res.loc[res["lambda"] == 0.0, "segment_hit_rate@10"].iloc[0])
    best = res.loc[res["segment_hit_rate@10"].idxmax()]
    base_fast = float(res.loc[res["lambda"] == 0.0, "fast_rate_in_top10"].iloc[0])
    best_fast = float(best["fast_rate_in_top10"])
    results["m3_segment_personalisation"] = {
        "model": "global ranking vs +segment prior",
        "task": "of the top 10 shown, how many are in the donor's own segment",
        "global_segment_hit_rate@10": round(global_p, 4),
        "best_lambda": float(best["lambda"]),
        "segment_hit_rate@10": round(float(best["segment_hit_rate@10"]), 4),
        "lift": round(float(best["segment_hit_rate@10"]) - global_p, 4),
        "fast_adoption_rate_in_top10_global": round(base_fast, 4),
        "fast_adoption_rate_in_top10_segment": round(best_fast, 4),
        "sweep": [{"lambda": float(r["lambda"]),
                   "segment_hit_rate@10": round(r["segment_hit_rate@10"], 4),
                   "fast_rate_in_top10": round(r["fast_rate_in_top10"], 4)}
                  for _, r in res.iterrows()],
        "note": ("a segment prior is constant within a segment, so it cannot reorder a segment; "
                 "it moves whole segments up the global list, which is what we measure"),
    }
    print("[M3 ]", results["m3_segment_personalisation"], flush=True)

    # ------------------------------------------------------------- save
    np.save(out / "oof_fast.npy", oof_fast)
    np.save(out / "oof_meta.npy", oof_meta)
    np.save(out / "oof_cls.npy", oof_cls)
    np.save(out / "oof_fee.npy", oof_fee)
    np.save(out / "seg_oof.npy", seg_oof)
    np.save(out / "contrib_fast.npy", contrib)
    pd.DataFrame({"PetID": df["PetID"], "oof_fast": oof_fast, "oof_meta": oof_meta,
                  "pred_fee": pred_fee}).to_csv(out / "oof_preds.csv", index=False)
    save_json(out / "model_metrics.json", results)
    save_json(out / "feature_importance.json",
              {"features": feats_f, "importance": imp.to_dict("records")[:30]})
    print("[save] artifacts ->", out, flush=True)


if __name__ == "__main__":
    main()
