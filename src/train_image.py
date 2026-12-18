"""FurFund image model — GPU (GTX 1080 Ti).

Two arms, both out-of-fold:

1. ``linear``  frozen ImageNet backbone -> ridge/logistic probe. Fast, gives a
   clean "how much of the signal is in the pixels" number.
2. ``cnn``     end-to-end fine-tune (torchvision resnet18 / efficientnet_b0),
   5-fold, with augmentation. This is the arm that goes into the app.

The image model earns its place in the product in two ways:
  * it is a third view on "will a supporter respond to this listing" and
  * its per-photo quality statistics drive concrete, actionable photo advice
    for shelters ("this shot is too dark"), which is a free lever on
    sponsorship response.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.common import ARTIFACTS, COMPETITION_DIR, DATA_RAW, SEED, ensure_dirs, save_json  # noqa: E402


def image_dir(root: Path) -> Path:
    for cand in (root / COMPETITION_DIR / "train_images", root / "train_images",
                 root / "data" / "train_images"):
        if cand.exists():
            return cand
    raise SystemExit(f"train_images not found under {root}")


def list_pet_images(root: Path, per_pet: int = 3) -> dict[str, list[str]]:
    d = image_dir(root)
    out: dict[str, list[str]] = {}
    for p in sorted(d.glob("*.jpg")):
        pet = p.stem.rsplit("-", 1)[0]
        lst = out.setdefault(pet, [])
        if len(lst) < per_pet:
            lst.append(str(p))
    return out


def build_transforms(size: int, train: bool):
    from torchvision import transforms as T
    if train:
        return T.Compose([
            T.RandomResizedCrop(size, scale=(0.7, 1.0), ratio=(0.85, 1.18)),
            T.RandomHorizontalFlip(),
            T.ColorJitter(brightness=0.25, contrast=0.25, saturation=0.2),
            T.ToTensor(),
            T.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225]),
        ])
    return T.Compose([
        T.Resize(int(size * 1.14)),
        T.CenterCrop(size),
        T.ToTensor(),
        T.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225]),
    ])


class PetDataset(torch.utils.data.Dataset if False else object):
    pass


def make_dataset(pets, labels, files, transform):
    import torch
    from PIL import Image

    class DS(torch.utils.data.Dataset):
        def __init__(self, pets, labels, files, transform):
            self.pets, self.labels, self.files, self.t = pets, labels, files, transform

        def __len__(self):
            return len(self.pets)

        def __getitem__(self, i):
            fl = self.files[self.pets[i]]
            img = Image.open(fl[0]).convert("RGB")
            return self.t(img), float(self.labels[i])

    return DS(pets, labels, files, transform)


def photo_quality(root: Path, files: dict[str, list[str]]) -> pd.DataFrame:
    """Per-pet photo quality signals used for the shelter photo-advice panel."""
    from concurrent.futures import ProcessPoolExecutor
    from PIL import Image
    import glob

    d = image_dir(root)
    paths = sorted(glob.glob(str(d / "*.jpg")))

    def stat_one(path):
        try:
            with Image.open(path) as im:
                im = im.convert("RGB")
                w, h = im.size
                g = np.asarray(im.convert("L").resize((96, 96)), dtype=np.float32) / 255.0
                bright = float(g.mean())
                lap = (g[1:-1, 1:-1] * 4 - g[:-2, 1:-1] - g[2:, 1:-1] - g[1:-1, :-2] - g[1:-1, 2:])
                sharp = float(lap.var())
            return [os.path.basename(path).rsplit("-", 1)[0], w, h, bright, sharp]
        except Exception:
            return None

    rows = []
    with ProcessPoolExecutor(max_workers=12) as ex:
        for r in ex.map(stat_one, paths, chunksize=64):
            if r:
                rows.append(r)
    imgs = pd.DataFrame(rows, columns=["PetID", "w", "h", "bright", "sharp"])
    agg = imgs.groupby("PetID").agg(n_photos=("PetID", "size"), mean_w=("w", "mean"),
                                     mean_h=("h", "mean"), mean_bright=("bright", "mean"),
                                     mean_sharp=("sharp", "mean")).reset_index()
    agg["min_res"] = np.minimum(agg["mean_w"], agg["mean_h"])
    return agg


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="/home/mony/petfinder/data")
    ap.add_argument("--work", default="/home/mony/petfinder/work")
    ap.add_argument("--out", default=str(ARTIFACTS))
    ap.add_argument("--folds", type=int, default=5)
    ap.add_argument("--epochs", type=int, default=6)
    ap.add_argument("--size", type=int, default=176)
    ap.add_argument("--arch", default="resnet18")
    ap.add_argument("--batch", type=int, default=64)
    ap.add_argument("--lr", type=float, default=3e-4)
    ap.add_argument("--mode", default="cnn", choices=["cnn", "probe", "both"])
    ap.add_argument("--per-pet", type=int, default=1)
    args = ap.parse_args()

    import torch
    import torch.nn as nn
    from torch.utils.data import DataLoader
    from sklearn.model_selection import StratifiedKFold
    from sklearn.linear_model import LogisticRegression
    from sklearn.metrics import roc_auc_score, log_loss, accuracy_score

    root = Path(args.data)
    out = Path(args.out)
    ensure_dirs(out)
    torch.manual_seed(SEED)
    np.random.seed(SEED)

    feats_path = Path(args.work) / "train_feats.csv" if args.work else root / "train_feats.csv"
    feats = pd.read_csv(feats_path, low_memory=False)
    files = list_pet_images(root, per_pet=3)
    feats = feats[feats["PetID"].isin(files.keys())].reset_index(drop=True)
    print(f"[img] {len(feats)} pets with photos")

    # ------------------------------------------------- photo quality stats
    pq = photo_quality(root, files)
    pq.to_csv(out / "photo_quality.csv", index=False)
    print(f"[img] photo quality for {len(pq)} pets")

    labels = feats["target_fast"].values.astype(float)
    pets = feats["PetID"].tolist()
    skf = StratifiedKFold(n_splits=args.folds, shuffle=True, random_state=SEED)
    results = {"photo_quality_rows": int(len(pq))}

    # ------------------------------------------------------- frozen probe
    if args.mode in ("probe", "both"):
        import torchvision
        from torchvision import transforms as T
        backbone = torchvision.models.resnet50(weights="IMAGENET1K_V2")
        backbone.fc = nn.Identity()
        backbone.eval().cuda()
        tf = T.Compose([T.Resize(224), T.CenterCrop(224), T.ToTensor(),
                        T.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225])])
        feats_vec = np.zeros((len(pets), 2048), dtype=np.float32)
        with torch.no_grad():
            for i, p in enumerate(pets):
                img = tf(Image.open(files[p][0]).convert("RGB")).unsqueeze(0).cuda()
                feats_vec[i] = backbone(img).squeeze(0).cpu().numpy()
                if (i + 1) % 2000 == 0:
                    print(f"[probe] {i+1}/{len(pets)}")
        np.save(out / "img_feats.npy", feats_vec)
        oof = np.zeros(len(labels))
        for tr, te in skf.split(feats_vec, labels):
            m = LogisticRegression(max_iter=2000, C=0.05)
            m.fit(feats_vec[tr], labels[tr])
            oof[te] = m.predict_proba(feats_vec[te])[:, 1]
        results["image_probe_resnet50"] = {
            "model": "frozen ImageNet ResNet-50 + logistic probe",
            "task": "P(adopted within a month)",
            "roc_auc": round(float(roc_auc_score(labels, oof)), 4),
            "log_loss": round(float(log_loss(labels, oof)), 4),
            "accuracy": round(float(accuracy_score(labels, (oof >= 0.5).astype(int))), 4),
        }
        print("[probe]", results["image_probe_resnet50"])
        np.save(out / "oof_img_probe.npy", oof)

    # ----------------------------------------------------- fine-tuned CNN
    if args.mode in ("cnn", "both"):
        import torchvision
        tv = torchvision.models
        if args.arch == "resnet18":
            net = tv.resnet18(weights="IMAGENET1K_V1")
            net.fc = nn.Linear(512, 1)
        elif args.arch == "resnet50":
            net = tv.resnet50(weights="IMAGENET1K_V2")
            net.fc = nn.Linear(2048, 1)
        else:
            net = tv.efficientnet_b0(weights="IMAGENET1K_V1")
            net.classifier[1] = nn.Linear(1280, 1)
        net = net.cuda()

        oof = np.zeros(len(labels))
        fold_auc, fold_acc = [], []
        t0 = time.time()
        for fold, (tr, te) in enumerate(skf.split(pets, labels)):
            tr_ds = make_dataset([pets[i] for i in tr], labels[tr], files, build_transforms(args.size, True))
            te_ds = make_dataset([pets[i] for i in te], labels[te], files, build_transforms(args.size, False))
            tr_dl = DataLoader(tr_ds, batch_size=args.batch, shuffle=True, num_workers=6, drop_last=True, pin_memory=True)
            te_dl = DataLoader(te_ds, batch_size=args.batch, shuffle=False, num_workers=6, pin_memory=True)
            opt = torch.optim.AdamW(net.parameters(), lr=args.lr, weight_decay=1e-4)
            sched = torch.optim.lr_scheduler.OneCycleLR(opt, max_lr=args.lr, steps_per_epoch=len(tr_dl),
                                                        epochs=args.epochs)
            lossf = nn.BCEWithLogitsLoss()
            scaler = torch.amp.GradScaler("cuda")
            for ep in range(args.epochs):
                net.train()
                tot = 0.0
                for xb, yb in tr_dl:
                    xb, yb = xb.cuda(non_blocking=True), yb.cuda(non_blocking=True)
                    opt.zero_grad(set_to_none=True)
                    with torch.amp.autocast("cuda", dtype=torch.bfloat16):
                        out_ = net(xb).squeeze(-1)
                        loss = lossf(out_, yb)
                    scaler.scale(loss).backward()
                    scaler.step(opt)
                    scaler.update()
                    sched.step()
                    tot += float(loss)
                print(f"[cnn] fold {fold} ep {ep+1}/{args.epochs} loss={tot/max(len(tr_dl),1):.4f} "
                      f"({time.time()-t0:.0f}s)")
            net.eval()
            ps = []
            with torch.no_grad():
                for xb, yb in te_dl:
                    with torch.amp.autocast("cuda", dtype=torch.bfloat16):
                        ps.append(torch.sigmoid(net(xb.cuda(non_blocking=True)).squeeze(-1)).float().cpu().numpy())
            p = np.concatenate(ps)
            oof[te] = p
            fold_auc.append(round(float(roc_auc_score(labels[te], p)), 4))
            fold_acc.append(round(float(accuracy_score(labels[te], (p >= 0.5).astype(int))), 4))
            print(f"[cnn] fold {fold} auc={fold_auc[-1]} acc={fold_acc[-1]}")

        results["image_cnn"] = {
            "model": f"{args.arch} fine-tuned end to end ({args.size}px, {args.epochs} epochs)",
            "task": "P(adopted within a month)",
            "roc_auc": round(float(roc_auc_score(labels, oof)), 4),
            "log_loss": round(float(log_loss(labels, oof)), 4),
            "accuracy": round(float(accuracy_score(labels, (oof >= 0.5).astype(int))), 4),
            "fold_roc_auc": fold_auc,
            "fold_accuracy": fold_acc,
        }
        print("[cnn ]", results["image_cnn"])
        pd.DataFrame({"PetID": pets, "img_prob": oof}).to_csv(out / "image_prob.csv", index=False)
        np.save(out / "oof_img_cnn.npy", oof)

    save_json(out / "image_metrics.json", results)


if __name__ == "__main__":
    from PIL import Image  # noqa: E402  (used inside closures)
    main()
