"""Build the modelling dataframe from the raw PetFinder.my adoption data.

Schema of the competition's ``train.csv`` (the original PetFinder.my export):

    Type, Name, Age, Breed1, Breed2, Gender, Color1, Color2, Color3,
    MaturitySize, FurLength, Vaccinated, Dewormed, Sterilized, Health,
    Quantity, Fee, State, RescuerID, VideoAmt, Description, PetID, PhotoAmt,
    AdoptionSpeed

``Age`` is in months, ``Type`` 1=dog / 2=cat, the three status columns are
1=No / 2=Yes / 3=Not sure, ``Health`` 1=Healthy / 2=Minor / 3=Serious.
``RescuerID``, ``VideoAmt`` and ``Description`` are genuine engagement
signals and are engineered here rather than dropped.
"""
from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.common import ensure_dirs  # noqa: E402

GENDER = {1: "Male", 2: "Female", 3: "Mixed"}
MATURITY = {1: "Small", 2: "Medium", 3: "Large", 4: "Extra Large"}
FUR = {1: "Short", 2: "Medium", 3: "Long"}
YESNO = {1: "No", 2: "Yes", 3: "Not sure"}
HEALTH = {1: "Healthy", 2: "Minor injury", 3: "Serious"}


def age_band(months: float) -> str:
    if months < 3:
        return "baby"
    if months < 12:
        return "young"
    if months < 36:
        return "adult"
    return "senior"


def build_features(root: Path, image_stats: pd.DataFrame | None = None) -> pd.DataFrame:
    base = root
    if not (base / "train.csv").exists():
        base = root / "petfinder-adoption-prediction"
    train = pd.read_csv(base / "train.csv")
    breed = pd.read_csv(base / "breed_labels.csv")
    color = pd.read_csv(base / "color_labels.csv")
    state = pd.read_csv(base / "state_labels.csv")

    df = train.copy()
    b = breed.set_index("BreedID")
    c = color.set_index("ColorID")
    s = state.set_index("StateID")

    df["breed1_name"] = df["Breed1"].map(b["BreedName"]).fillna("Unknown")
    df["breed2_name"] = df["Breed2"].map(b["BreedName"]).fillna("None")
    df["breed1_species"] = df["Breed1"].map(b["Type"]).fillna(0).astype(int)
    df["is_mixed_breed"] = (df["Breed1"] == 0).astype(int)
    df["has_breed2"] = (df["Breed2"] != 0).astype(int)
    df["same_breed"] = ((df["Breed2"] != 0) & (df["Breed1"] == df["Breed2"])).astype(int)

    df["species"] = np.where(df["Type"] == 2, "cat", "dog")
    df["gender"] = df["Gender"].map(GENDER).fillna("Unknown")
    df["size"] = df["MaturitySize"].map(MATURITY).fillna("Unknown")
    df["fur_length"] = df["FurLength"].map(FUR).fillna("Unknown")
    df["vaccinated"] = df["Vaccinated"].map(YESNO).fillna("Unknown")
    df["dewormed"] = df["Dewormed"].map(YESNO).fillna("Unknown")
    df["sterilized"] = df["Sterilized"].map(YESNO).fillna("Unknown")
    df["health"] = df["Health"].map(HEALTH).fillna("Unknown")
    df["color1_name"] = df["Color1"].map(c["ColorName"]).fillna("Unknown")
    df["color2_name"] = df["Color2"].map(c["ColorName"]).fillna("Unknown")
    df["state_name"] = df["State"].map(s["StateName"]).fillna("Unknown")

    df["age_months"] = df["Age"].astype(float)
    df["age_band"] = df["age_months"].apply(age_band)
    df["is_baby"] = (df["age_months"] < 3).astype(int)
    df["is_senior"] = (df["age_months"] >= 60).astype(int)

    df["fee"] = df["Fee"].astype(float)
    df["fee_zero"] = (df["Fee"] == 0).astype(int)
    df["log_fee"] = np.log1p(df["Fee"])
    df["quantity"] = df["Quantity"].astype(float)
    df["photo_qty"] = df["PhotoAmt"].fillna(0).astype(float)
    df["has_video"] = (df["VideoAmt"].fillna(0) > 0).astype(int)
    df["video_qty"] = df["VideoAmt"].fillna(0).astype(float)

    # care flags
    df["health_severity"] = df["Health"].map({1: 0, 2: 1, 3: 2}).fillna(0).astype(int)
    df["needs_medical"] = (df["Health"] >= 2).astype(int)
    df["sterilized_flag"] = (df["Sterilized"] == 2).astype(int)
    df["vaccinated_flag"] = (df["Vaccinated"] == 2).astype(int)
    df["dewormed_flag"] = (df["Dewormed"] == 2).astype(int)
    df["care_ready"] = (df["vaccinated_flag"] + df["sterilized_flag"] + df["dewormed_flag"])

    # description: length and the words that move adopters
    desc = df["Description"].fillna("").astype(str)
    df["desc_len"] = desc.str.len()
    df["desc_words"] = desc.str.split().str.len()
    df["desc_has_vaccine"] = desc.str.contains("vaccin", case=False).astype(int)
    df["desc_has_neuter"] = desc.str.contains("neuter|spay|sterilis", case=False, regex=True).astype(int)
    df["desc_has_free"] = desc.str.contains(r"\bfree\b", case=False).astype(int)
    df["desc_has_vet"] = desc.str.contains("vet", case=False).astype(int)
    df["desc_exclaims"] = desc.str.count("!")
    df["has_description"] = (df["desc_len"] > 0).astype(int)

    # names: a named animal tends to attract more attention than "No Name Yet"
    nm = df["Name"].fillna("").astype(str)
    df["is_named"] = ((df["Name"].notna()) & (nm.str.strip() != "") &
                      (nm.str.lower() != "no name yet")).astype(int)

    # target
    df["target_fast"] = (df["AdoptionSpeed"] <= 1).astype(int)
    df["target_class"] = df["AdoptionSpeed"].astype(int)

    if image_stats is not None and len(image_stats):
        df = df.merge(image_stats, on="PetID", how="left")
    else:
        for col in ["n_images", "img_bright", "img_sat", "img_contrast", "img_sharp",
                    "img_colorfulness", "img_aspect"]:
            df[col] = np.nan
    df["has_photo_stats"] = df["n_images"].notna().astype(int)
    df["n_images"] = df["n_images"].fillna(0.0)
    for col in ["img_bright", "img_sat", "img_contrast", "img_sharp",
                "img_colorfulness", "img_aspect"]:
        df[col] = df[col].fillna(df[col].median() if df[col].notna().any() else 0.0)

    return df



def _stat_one(path):
    """Module level so it can be pickled for the process pool."""
    from PIL import Image
    try:
        with Image.open(path) as im:
            im = im.convert("RGB")
            w, h = im.size
            px = np.asarray(im.resize((64, 64)), dtype=np.float32) / 255.0
            gray = px.mean(axis=2)
            bright = float(gray.mean())
            contrast = float(gray.std())
            r, g, bl = px[..., 0].ravel(), px[..., 1].ravel(), px[..., 2].ravel()
            rg = np.abs(r - g)
            yb = np.abs(0.5 * (r + g) - bl)
            colorfulness = float(np.sqrt(rg.std() ** 2 + yb.std() ** 2) +
                                 0.3 * np.sqrt(rg.mean() ** 2 + yb.mean() ** 2))
            mx, mn = px.max(axis=2), px.min(axis=2)
            sat = float(np.where(mx > 0, (mx - mn) / np.maximum(mx, 1e-6), 0).mean())
            lap = (gray[1:-1, 1:-1] * 4 - gray[:-2, 1:-1] - gray[2:, 1:-1] -
                   gray[1:-1, :-2] - gray[1:-1, 2:])
            sharp = float(lap.var())
        pet = os.path.basename(path).rsplit("-", 1)[0]
        return [pet, w, h, bright, sat, contrast, sharp, colorfulness]
    except Exception:
        return None


def image_stats_for(img_dir: Path, workers: int = 12) -> pd.DataFrame:
    """Cheap, robust photo statistics per animal.

    Brightness / saturation / contrast / sharpness / colourfulness tell a
    shelter *why* a listing underperforms, which is a free lever on response.
    """
    from concurrent.futures import ProcessPoolExecutor
    import glob
    from PIL import Image

    files = sorted(glob.glob(str(img_dir / "*.jpg")))
    print(f"[img] scanning {len(files)} photos", flush=True)
    if not files:
        return pd.DataFrame(columns=["PetID"])

    rows = []
    with ProcessPoolExecutor(max_workers=workers) as ex:
        for i, r in enumerate(ex.map(_stat_one, files, chunksize=64)):
            if r:
                rows.append(r)
            if (i + 1) % 10000 == 0:
                print(f"[img] {i+1}/{len(files)}", flush=True)
    imgs = pd.DataFrame(rows, columns=["PetID", "img_w", "img_h", "img_bright", "img_sat",
                                       "img_contrast", "img_sharp", "img_colorfulness"])
    agg = imgs.groupby("PetID").agg(
        n_images=("PetID", "size"),
        img_w=("img_w", "mean"), img_h=("img_h", "mean"),
        img_bright=("img_bright", "mean"), img_sat=("img_sat", "mean"),
        img_contrast=("img_contrast", "mean"), img_sharp=("img_sharp", "mean"),
        img_colorfulness=("img_colorfulness", "mean")).reset_index()
    agg["img_aspect"] = agg["img_w"] / agg["img_h"].replace(0, np.nan)
    return agg


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="/home/mony/petfinder")
    ap.add_argument("--out", default="/home/mony/petfinder/work")
    ap.add_argument("--img-dir", default="/home/mony/petfinder/data/train_images")
    ap.add_argument("--skip-images", action="store_true")
    args = ap.parse_args()

    root = Path(args.data)
    out = Path(args.out)
    ensure_dirs(out)

    stats = None
    if not args.skip_images and Path(args.img_dir).exists():
        stats = image_stats_for(Path(args.img_dir))
        if len(stats):
            stats.to_csv(out / "image_stats.csv", index=False)
            print(f"[img] wrote {out/'image_stats.csv'} ({len(stats)} animals)", flush=True)

    df = build_features(root, stats)
    # the raw free-text columns are not needed downstream; drop them so the
    # intermediate frame stays small and CSV-safe
    df = df.drop(columns=[c for c in ("Name", "Description") if c in df.columns])
    df.to_csv(out / "train_feats.csv", index=False)
    print(f"[data] wrote {out/'train_feats.csv'} shape={df.shape}", flush=True)
    print(df["target_class"].value_counts().sort_index())
    print(f"fast rate: {df['target_fast'].mean():.4f}")
    print(f"animals with photo stats: {int(df['has_photo_stats'].sum())} / {len(df)}")


if __name__ == "__main__":
    main()
