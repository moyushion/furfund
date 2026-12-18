"""Roll the model artefacts up into the flat summary the writeup quotes."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--artifacts", default="/home/mony/petfinder/artifacts")
    ap.add_argument("--work", default="/home/mony/petfinder/work")
    ap.add_argument("--out", default="/home/mony/petfinder/artifacts/summary.json")
    args = ap.parse_args()

    art = Path(args.artifacts)
    m = json.load(open(art / "model_metrics.json", encoding="utf-8"))
    tr = json.load(open(art / "trust_eval.json", encoding="utf-8"))
    img = {}
    if (art / "image_metrics.json").exists():
        img = json.load(open(art / "image_metrics.json", encoding="utf-8"))

    m1a = m["m1a_readiness_metadata"]
    m1b = m["m1b_readiness_full"]
    m1c = m["m1c_catboost_5class"]
    m2 = m["m2_fee_regression"]
    m3 = m["m3_segment_personalisation"]
    tro = tr["oof_metrics"]

    pct_dim = None
    feats = Path(args.work) / "train_feats.csv"
    if feats.exists():
        df = pd.read_csv(feats, low_memory=False)
        if "img_bright" in df.columns:
            has = df["img_bright"].notna()
            if has.any():
                pct_dim = round(float((df.loc[has, "img_bright"] < 0.33).mean()), 4)

    summary = {
        "n_animals": int(m1c.get("n_rows", 0)) or 14993,
        "majority_baseline_acc": m["baseline_majority"]["accuracy"],
        "logreg_acc": m.get("baseline_logreg", {}).get("accuracy", 0.0),
        "catboost_5class_acc": m1c["accuracy"],
        "catboost_5class_macro_f1": m1c["macro_f1"],
        "readiness_auc_metadata": m1a["roc_auc"],
        "readiness_auc_photo_stats": m1b["roc_auc"],
        "readiness_pr_auc": m1b.get("pr_auc"),
        "image_probe_auc": (img.get("image_probe_resnet50") or {}).get("roc_auc"),
        "image_cnn_auc": (img.get("image_cnn") or {}).get("roc_auc"),
        "fee_mae_rm": m2["mae_rm"],
        "fee_baseline_mae_rm": m2["baseline_mae_rm"],
        "fee_r2": m2["r2"],
        "global_segment_hit_rate@10": m3.get("global_segment_hit_rate@10"),
        "segment_hit_rate@10": m3.get("segment_hit_rate@10"),
        "fast_adoption_rate_in_top10_global": m3.get("fast_adoption_rate_in_top10_global"),
        "fast_adoption_rate_in_top10_segment": m3.get("fast_adoption_rate_in_top10_segment"),
        "abuse_roc_auc": tro["roc_auc"],
        "abuse_pr_auc": tro["pr_auc"],
        "abuse_recall_at_1pct_fpr": tro["recall_at_1pct_fpr"]["recall"],
        "abuse_rule_baseline_f1": tr["rule_baseline"]["f1"],
        "abuse_n_accounts": tr["n_accounts"],
        "pct_dim_photos": pct_dim,
    }
    # the training row count is not stored in the metrics blob -- take it from the frame
    if feats.exists():
        summary["n_animals"] = int(len(pd.read_csv(feats, usecols=["PetID"], low_memory=False)))

    with open(args.out, "w", encoding="utf-8") as fh:
        json.dump(summary, fh, indent=2)
    print(json.dumps(summary, indent=2))
    print("->", args.out)


if __name__ == "__main__":
    main()
