"""Fill the writeup placeholders with the real numbers from the artefacts.

    python scripts/fill_writeup.py writeup/furfund_writeup.md artifacts app/data/meta.json
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path


def main():
    tpl = Path(sys.argv[1] if len(sys.argv) > 1 else "writeup/furfund_writeup.md")
    art = Path(sys.argv[2] if len(sys.argv) > 2 else "artifacts")
    meta = json.load(open(sys.argv[3] if len(sys.argv) > 3 else "app/data/meta.json", encoding="utf-8"))

    metrics = json.load(open(art / "model_metrics.json", encoding="utf-8"))
    trust = json.load(open(art / "trust_eval.json", encoding="utf-8"))
    image = {}
    if (art / "image_metrics.json").exists():
        image = json.load(open(art / "image_metrics.json", encoding="utf-8"))

    m1 = metrics["m1_catboost_binary"]
    m1b = metrics["m1b_catboost_5class"]
    m2 = metrics["m2_fee_regression"]
    m3 = metrics["m3_segment_personalisation"]
    tr = trust["oof_metrics"]
    cost = meta["cost"]
    alloc = meta["allocation"]
    funnel = meta["funnel"]

    vals = {
        "APP_URL": meta.get("app_url", "https://example.com"),
        "NOTEBOOK_URL": meta.get("notebook_url", "https://kaggle.com/"),
        "GITHUB_URL": meta.get("github_url", "https://github.com/"),
        "WRITEUP_URL": meta.get("writeup_url", ""),
        "VIDEO_URL": meta.get("video_url", ""),
        "N_TRAIN": f"{meta['stats']['n_train']:,}",
        "N_FEATURES": str(meta["stats"]["n_features"]),
        "ACC_5CLASS": f"{m1b['accuracy']*100:.1f}",
        "ACC_MAJORITY": f"{metrics['baseline_majority']['accuracy']*100:.1f}",
        "ACC_LR": f"{metrics.get('baseline_logreg',{}).get('accuracy',0)*100:.1f}",
        "AUC_READY": f"{m1['roc_auc']:.3f}",
        "AUC_IMG": f"{image.get('image_cnn',{}).get('roc_auc',0):.3f}" if image.get("image_cnn") else "n/a",
        "PCT_DIM": "—",
        "MAE_FEE": f"{m2['mae_rm']:.0f}",
        "MAE_BASE": f"{m2['baseline_mae_rm']:.0f}",
        "PREC_SEG": f"{m3['segment_precision_at_10']*100:.1f}",
        "PREC_GLOBAL": f"{m3['global_precision_at_10']*100:.1f}",
        "TRUST_FEATURES": str(meta["trust"]["n_features"]),
        "TRUST_RECALL": f"{tr['recall_at_1pct_fpr']['recall']*100:.0f}",
        "TRUST_RULE_F1": f"{trust['rule_baseline']['f1']:.2f}",
        "C_HOST": f"{cost['hosting']:.2f}",
        "C_API": f"{cost['api']:.2f}",
        "C_DB": f"{cost['db']:.2f}",
        "C_INFER": f"{cost['inference']:.2f}",
        "C_PAY": f"{cost['payment']:.2f}",
        "C_TOTAL": f"{cost['total']:.2f}",
        "FUNDS": f"{meta['funds_per_1000']:.0f}",
        "F_VIEW": f"{funnel['view_rate']*100:.0f}",
        "F_START": f"{funnel['start_rate']*100:.1f}",
        "F_PAY": f"{funnel['pay_rate']*100:.0f}",
        "F_GIFT": f"{funnel['avg_gift']:.2f}",
        "RATIO": f"{meta['funds_per_1000']/max(cost['total'],0.01):.0f}",
        "PCT_CARE": str(alloc["pet_care"]),
        "PCT_OPS": str(alloc["shelter_ops"]),
        "PCT_PLATFORM": str(alloc["platform_fee"]),
    }

    txt = tpl.read_text(encoding="utf-8")
    missing = []

    def repl(m):
        key = m.group(1)
        if key in vals:
            return vals[key]
        missing.append(key)
        return m.group(0)

    out = re.sub(r"\{\{(\w+)\}\}", repl, txt)
    if missing:
        print("UNFILLED:", sorted(set(missing)))
    tpl.with_suffix(".filled.md").write_text(out, encoding="utf-8")
    words = len(re.sub(r"[#*`|>\-]", " ", out).split())
    print(f"wrote {tpl.with_suffix('.filled.md')} (~{words} words including the draft header)")
    print("--- key numbers ---")
    for k in ["ACC_5CLASS", "ACC_MAJORITY", "AUC_READY", "AUC_IMG", "MAE_FEE", "PREC_SEG",
              "PREC_GLOBAL", "TRUST_RECALL", "C_TOTAL", "FUNDS", "RATIO"]:
        print(f"  {k:14s} {vals[k]}")


if __name__ == "__main__":
    main()
