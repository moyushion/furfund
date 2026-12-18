"""Generate the small photo-export kernel.

The public notebook produces the model artefacts, but its catalogue refers to
listing photos. This helper kernel exports just those photos from Kaggle's
copy of the dataset, so the live demo does not fall back to placeholders.

It is fast (no models are trained) and stays private.
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "notebooks" / "photos"
OUT_DIR.mkdir(parents=True, exist_ok=True)


def code(text: str) -> dict:
    lines = text.strip("\n").split("\n")
    return {"cell_type": "code", "execution_count": None, "metadata": {}, "outputs": [],
            "source": [ln + "\n" for ln in lines[:-1]] + [lines[-1]]}


def md(text: str) -> dict:
    lines = text.strip("\n").split("\n")
    return {"cell_type": "markdown", "metadata": {},
            "source": [ln + "\n" for ln in lines[:-1]] + [lines[-1]]}


def build(pet_ids: list[str]) -> dict:
    return {
        "cells": [
            md(
                "# Photo export for the FurFund demo catalogue\n"
                "\n"
                "The public notebook `monyzliang/furfund-analysis` produces the model\n"
                "artefacts. This kernel does the one job that needs Kaggle's copy of the\n"
                "dataset: export the listing photos the demo catalogue refers to, so the\n"
                "live site never falls back to a placeholder.\n"
                "\n"
                "It reads the PetID list embedded below, finds their photos in the\n"
                "competition data, writes them as WebP, and records the mapping."
            ),
            code(
                "import json, hashlib, shutil\n"
                "from pathlib import Path\n"
                "from PIL import Image, ImageDraw\n"
                "\n"
                "OUT = Path('/kaggle/working/furfund_photos')\n"
                "if OUT.exists():\n"
                "    shutil.rmtree(OUT)\n"
                "OUT.mkdir(parents=True, exist_ok=True)\n"
                "\n"
                "IMG_DIR = None\n"
                "for cand in sorted(Path('/kaggle/input').rglob('train_images')):\n"
                "    if cand.is_dir():\n"
                "        IMG_DIR = cand\n"
                "        break\n"
                "print('image dir:', IMG_DIR)\n"
                "assert IMG_DIR is not None, 'train_images not found'\n"
                "\n"
                f"PET_IDS = {json.dumps(pet_ids)}\n"
                "print('pets:', len(PET_IDS))"
            ),
            code(
                "def cover_name(pid):\n"
                "    return 'pet-' + hashlib.md5(pid.encode()).hexdigest()[:12] + '.webp'\n"
                "\n"
                "exported = {}\n"
                "for n, pid in enumerate(PET_IDS):\n"
                "    srcs = sorted(IMG_DIR.glob(pid + '-*.jpg'))\n"
                "    if not srcs:\n"
                "        continue\n"
                "    names = []\n"
                "    for i, src in enumerate(srcs[:2]):\n"
                "        base = cover_name(pid)\n"
                "        dst = OUT / (base if i == 0 else base[:-5] + '-1.webp')\n"
                "        try:\n"
                "            im = Image.open(src).convert('RGB')\n"
                "            w, h = im.size\n"
                "            sc = 560 / max(w, h)\n"
                "            im = im.resize((max(1, int(w*sc)), max(1, int(h*sc))), Image.LANCZOS)\n"
                "            im.save(dst, 'WEBP', quality=72, method=4)\n"
                "            names.append('img/' + dst.name)\n"
                "        except Exception as e:\n"
                "            print('skip', pid, e)\n"
                "    if names:\n"
                "        exported[pid] = names\n"
                "    if (n + 1) % 200 == 0:\n"
                "        print('  ', n + 1, '/', len(PET_IDS), 'exported', len(exported))\n"
                "\n"
                "print('pets with photos:', len(exported), 'of', len(PET_IDS))\n"
                "json.dump(exported, open(OUT / 'photo_map.json', 'w'))\n"
                "print('wrote', OUT / 'photo_map.json')"
            ),
            code(
                "# One archive instead of ~1800 separate files: the Kaggle CLI "
                "downloads a kernel output file by file, which is far too slow.\n"
                "import tarfile\n"
                "ARCHIVE = Path('/kaggle/working/furfund_photos.tar.gz')\n"
                "with tarfile.open(ARCHIVE, 'w:gz') as tf://n"
                "    for p in sorted(OUT.iterdir()):\n"
                "        tf.add(p, arcname=p.name)\n"
                "print('archive:', ARCHIVE, ARCHIVE.stat().st_size // 1024, 'KB')\n"
                "print('members:', len(list(OUT.iterdir())))"
            ),
            code(
                "# a placeholder so an animal without a photo still renders\n"
                "ph = OUT / 'placeholder.webp'\n"
                "if not ph.exists():\n"
                "    im = Image.new('RGB', (560, 420), (232, 240, 238))\n"
                "    d = ImageDraw.Draw(im)\n"
                "    d.ellipse([190, 110, 370, 300], fill=(200, 222, 216))\n"
                "    d.text((232, 198), 'FurFund', fill=(90, 130, 122))\n"
                "    im.save(ph, 'WEBP', quality=80)\n"
                "print('webp files:', len(list(OUT.glob('*.webp'))))"
            ),
        ],
        "metadata": {
            "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
            "language_info": {"name": "python", "version": "3.13.0"},
        },
        "nbformat": 4,
        "nbformat_minor": 5,
    }


def main() -> None:
    pets = json.loads((ROOT / "app" / "data" / "pets.json").read_text(encoding="utf-8"))["pets"]
    ids = [p["id"] for p in pets]
    nb = build(ids)
    path = OUT_DIR / "furfund_photos.ipynb"
    path.write_text(json.dumps(nb, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"wrote {path} ({len(ids)} pet ids)")


if __name__ == "__main__":
    main()
