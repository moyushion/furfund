"""FurFund — shared paths, constants and small helpers."""
from __future__ import annotations

import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA_RAW = Path(os.environ.get("FURFUND_DATA", ROOT / "data_raw"))
ARTIFACTS = Path(os.environ.get("FURFUND_ARTIFACTS", ROOT / "artifacts"))
APP_STATIC = ROOT / "app"

# ---------------------------------------------------------------- competition
COMPETITION = "petfinder-ai-fur-good"
COMPETITION_DIR = "petfinder-adoption-prediction"

# Adoption speed semantics in the PetFinder.my adoption dataset.
# 0 -> sold immediately, 4 -> not sold / still available.
ADOPTION_SPEED_LABELS = {
    0: "Sold immediately",
    1: "Sold within a month",
    2: "Sold within three months",
    3: "Sold within six months",
    4: "Not sold yet",
}
# Lower speed == stronger demand. Used for "readiness" and "appeal" scores.
FAST_CLASSES = (0, 1)

# ------------------------------------------------------------------ the money
# Simulated allocation of a sponsorship. Percentages must sum to 100.
ALLOCATION_SPLIT = {
    "pet_care": 85,
    "shelter_ops": 10,
    "platform_fee": 5,
}

# Suggested sponsorship tiers in RM.
SPONSOR_TIERS = [10, 25, 50, 100]

# What one RM buys, expressed per month of care (filled in by the cost model).
CURRENCY = "RM"

SEED = 20261217


def ensure_dirs(*paths: Path) -> None:
    for p in paths:
        p.mkdir(parents=True, exist_ok=True)


def save_json(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(obj, fh, ensure_ascii=False, separators=(",", ":"))
    print(f"[save] {path} ({path.stat().st_size/1024:.1f} KB)")


def load_json(path: Path):
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)
