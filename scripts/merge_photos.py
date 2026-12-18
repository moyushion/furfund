"""Merge photos exported by the Kaggle photo kernel into the app.

The photo kernel writes one tarball containing a WebP per listing photo plus
`photo_map.json`. This installs them into `app/img/` and rewrites the `photo`
and `photos` fields of `app/data/pets.json` so the catalogue points at the
real photos instead of the placeholder.

Usage:
    python scripts/merge_photos.py --archive /path/to/furfund_photos.tar.gz
"""
from __future__ import annotations

import argparse
import json
import shutil
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--archive", default="", help="tarball with the photos")
    ap.add_argument("--src", default="", help="folder holding the exported .webp files")
    ap.add_argument("--app", default=str(ROOT / "app"))
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    app = Path(args.app)
    img_dir = app / "img"
    img_dir.mkdir(parents=True, exist_ok=True)

    pets_path = app / "data" / "pets.json"
    pets = json.loads(pets_path.read_text(encoding="utf-8"))["pets"]
    by_id = {p["id"]: p for p in pets}

    photo_map = {}
    webps: list[str] = []

    if args.archive:
        with tarfile.open(args.archive, "r:gz") as tf:
            members = [m for m in tf.getmembers() if m.isfile()]
            map_member = next((m for m in members if m.name.endswith("photo_map.json")), None)
            if map_member is None:
                print("!! the archive has no photo_map.json")
                return 1
            f = tf.extractfile(map_member)
            photo_map = json.loads(f.read().decode("utf-8"))
            webps = [Path(m.name).name for m in members if m.name.endswith(".webp")]
            if not args.dry_run:
                for m in members:
                    if not m.name.endswith(".webp"):
                        continue
                    target = img_dir / Path(m.name).name
                    if target.exists():
                        continue
                    src = tf.extractfile(m)
                    if src is None:
                        continue
                    with open(target, "wb") as out:
                        shutil.copyfileobj(src, out)
    else:
        src_dir = Path(args.src)
        map_file = src_dir / "photo_map.json"
        if not map_file.exists():
            print(f"!! no photo_map.json in {src_dir}")
            return 1
        photo_map = json.loads(map_file.read_text(encoding="utf-8"))
        webps = [p.name for p in src_dir.glob("*.webp")]
        if not args.dry_run:
            for name in webps:
                target = img_dir / name
                if target.exists():
                    continue
                shutil.copy2(src_dir / name, target)

    if not args.dry_run:
        for pid, names in photo_map.items():
            pet = by_id.get(pid)
            if not pet:
                continue
            pet["photos"] = names
            pet["photo"] = names[0]

        pets_path.write_text(
            json.dumps({"pets": pets}, ensure_ascii=False, separators=(",", ":")),
            encoding="utf-8",
        )

    with_photos = [p for p in pets if p.get("photos")]
    print(f"photo_map entries : {len(photo_map)}")
    print(f"webp files in archive: {len(webps)}")
    print(f"pets with photos  : {len(with_photos)} / {len(pets)} "
          f"({len(with_photos)/max(len(pets),1)*100:.0f}%)")
    if not args.dry_run:
        missing = [n for p in with_photos for n in p["photos"]
                   if not (app / n).exists()]
        print(f"referenced but absent on disk: {len(missing)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
