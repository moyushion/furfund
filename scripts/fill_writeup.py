"""Fill the writeup placeholders with the real numbers from the notebook run.

The notebook exports `summary.json` (and `meta.json`) next to the artefacts;
this script turns those into the final writeup markdown.

    python scripts/fill_writeup.py --summary artifacts/summary.json \
        --meta app/data/meta.json --out writeup/furfund_writeup.filled.md
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]



def _photo_sentence(m: dict) -> str:
    """One sentence describing the photo model -- the wording has to work
    whether or not a photo arm actually ran in this execution."""
    cnn = m.get("image_cnn_auc")
    probe = m.get("image_probe_auc")
    if cnn:
        out = f" A fine-tuned ResNet-18 reaches **{cnn:.3f}** ROC-AUC on photos alone."
        if probe:
            out += f" A frozen ImageNet backbone reaches **{probe:.3f}** on the same task."
        return out
    if probe:
        return (f" A frozen ImageNet ResNet-50 probe reaches **{probe:.3f}** ROC-AUC "
                f"on photos alone; end-to-end fine-tuning was not run.")
    return (" No photo model was trained in this execution, so we make no claim "
            "about what the images alone can predict.")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--summary", default=str(ROOT / "artifacts" / "summary.json"))
    ap.add_argument("--meta", default=str(ROOT / "app" / "data" / "meta.json"))
    ap.add_argument("--template", default=str(ROOT / "writeup" / "furfund_writeup.md"))
    ap.add_argument("--out", default=str(ROOT / "writeup" / "furfund_writeup.filled.md"))
    ap.add_argument("--app-url", default="")
    ap.add_argument("--notebook-url", default="https://www.kaggle.com/code/monyzliang/furfund-analysis")
    ap.add_argument("--github-url", default="https://github.com/moyushion/furfund")
    args = ap.parse_args()

    summary = json.load(open(args.summary, encoding="utf-8"))
    meta = json.load(open(args.meta, encoding="utf-8"))
    cost = meta["cost"]
    alloc = meta["allocation"]
    funnel = meta["funnel"]
    funds = meta["funds_per_1000"]
    m = summary

    vals = {
        "APP_URL": args.app_url,
        "NOTEBOOK_URL": args.notebook_url,
        "GITHUB_URL": args.github_url,
        "N_TRAIN": f"{m.get('n_animals', 0):,}",
        "N_FEATURES": str(meta["stats"].get("n_features", 0)),
        "ACC_5CLASS": f"{(m.get('catboost_5class_acc') or 0)*100:.1f}",
        "ACC_MAJORITY": f"{(m.get('majority_baseline_acc') or 0)*100:.1f}",
        "ACC_LR": f"{(m.get('logreg_acc') or 0)*100:.1f}",
        "AUC_READY": f"{(m.get('readiness_auc_metadata') or 0):.3f}",
        "AUC_READY_PHOTO": f"{(m.get('readiness_auc_photo_stats') or 0):.3f}",
        "AUC_IMG": (f"{(m.get('image_cnn_auc') or m.get('image_probe_auc')):.3f}" if (m.get('image_cnn_auc') or m.get('image_probe_auc')) else "n/a"),
        "PHOTO_MODEL_SENTENCE": _photo_sentence(m),
        "MAE_FEE": f"{m.get('fee_mae_rm', 0):.2f}",
        "MAE_BASE": f"{m.get('fee_baseline_mae_rm', 0):.0f}",
        "PREC_SEG": f"{(m.get('segment_hit_rate@10') or 0)*100:.1f}",
        "PREC_GLOBAL": f"{(m.get('global_segment_hit_rate@10') or 0)*100:.1f}",
        "FAST_TOP10_GLOBAL": f"{(m.get('fast_adoption_rate_in_top10_global') or 0)*100:.1f}",
        "FAST_TOP10_SEG": f"{(m.get('fast_adoption_rate_in_top10_segment') or 0)*100:.1f}",
        "PCT_DIM": f"{(m.get('pct_dim_photos') or 0)*100:.0f}",
        "TRUST_FEATURES": str(meta["trust"]["n_features"]),
        "TRUST_RECALL": f"{(m.get('abuse_recall_at_1pct_fpr') or 0)*100:.0f}",
        "TRUST_AUC": f"{(m.get('abuse_roc_auc') or 0):.3f}",
        "TRUST_RULE_F1": f"{(m.get('abuse_rule_baseline_f1') or 0):.2f}",
        "C_HOST": f"{cost['hosting']:.2f}",
        "C_API": f"{cost['api']:.2f}",
        "C_DB": f"{cost['db']:.2f}",
        "C_INFER": f"{cost['inference']:.2f}",
        "C_PAY": f"{cost.get('payment_on_funds', 0):.2f}",
        "C_TOTAL": f"{cost['total']:.2f}",
        "FUNDS": f"{funds:.0f}",
        "F_VIEW": f"{funnel['view_rate']*100:.0f}",
        "F_START": f"{funnel['start_rate']*100:.1f}",
        "F_PAY": f"{funnel['pay_rate']*100:.0f}",
        "F_GIFT": f"{funnel['avg_gift']:.2f}",
        "RATIO": f"{funds/max(cost['total'],0.01):.0f}",
        "VIDEO_MINUTES": "2:14",
        "VIDEO_URL": "https://youtu.be/wa6Jo3B_l5U",
        "PCT_CARE": str(alloc["pet_care"]),
        "PCT_OPS": str(alloc["shelter_ops"]),
        "PCT_PLATFORM": str(alloc["platform_fee"]),
    }

    tpl = Path(args.template).read_text(encoding="utf-8")
    missing = []

    def repl(mo):
        k = mo.group(1)
        if k in vals:
            return vals[k]
        missing.append(k)
        return mo.group(0)

    out = re.sub(r"\{\{(\w+)\}\}", repl, tpl)

    # The template carries a drafting preamble ("draft", "placeholders are
    # filled by ..."). That is scaffolding for us, not for a judge, so the
    # submitted file starts at the first heading.
    # NOTE: split on a line that is exactly "---" -- splitting on the string
    # "---" also cuts at Markdown table separators and under-counts the body.
    m = re.search(r"^---\s*$", out, re.M)
    body = out[m.end():].lstrip("\n") if m else out

    Path(args.out).write_text(body, encoding="utf-8")
    if missing:
        print("UNFILLED placeholders:", sorted(set(missing)))

    # count the way a reviewer would: words of the body, ignoring the
    # Markdown table separator rows
    counted = "\n".join(l for l in body.split("\n")
                         if not re.match(r"^\s*\|[\s\-:|]+\|\s*$", l))
    words = len(re.sub(r"[#*`>|-]", " ", counted).split())
    print(f"wrote {args.out}")
    print(f"word count (body only): {words} / 1500"
          + ("  OK" if words <= 1500 else f"  OVER by {words - 1500}"))
    print("--- numbers used ---")
    for k, v in vals.items():
        print(f"  {k:18s} {v}")


if __name__ == "__main__":
    main()
