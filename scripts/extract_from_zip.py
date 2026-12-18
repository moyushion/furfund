#!/usr/bin/env python
"""Extract readable ZIP entries from the partially downloaded bundle.

The Kaggle bundle is a normal zip: each entry has its own local header, so a
prefix of the file already contains whole images. We scan for local file
headers and carve out the entries whose bytes are fully present.
"""
from __future__ import annotations

import argparse
import os
import struct
import sys
import zlib
from pathlib import Path

LOCAL_SIG = b"PK\x03\x04"
DATA_SIG = b"PK\x07\x08"


def parse_local_header(buf: bytes, pos: int):
    if buf[pos:pos + 4] != LOCAL_SIG:
        return None
    try:
        (ver, flags, method, mtime, mdate, crc, csize, usize, nlen, elen) = struct.unpack_from("<HHHHHIIIHH", buf, pos + 4)
    except struct.error:
        return None
    name = buf[pos + 30: pos + 30 + nlen]
    if nlen == 0 or nlen > 400:
        return None
    try:
        name = name.decode("utf-8")
    except UnicodeDecodeError:
        return None
    extra = buf[pos + 30 + nlen: pos + 30 + nlen + elen]
    # ZIP64 extended information: sizes live in the extra field when the
    # 32-bit fields are 0xFFFFFFFF
    if csize == 0xFFFFFFFF or usize == 0xFFFFFFFF:
        off = 0
        while off + 4 <= len(extra):
            hid, hsz = struct.unpack_from("<HH", extra, off)
            data = extra[off + 4: off + 4 + hsz]
            if hid == 0x0001:
                doff = 0
                if usize == 0xFFFFFFFF and doff + 8 <= len(data):
                    usize = struct.unpack_from("<Q", data, doff)[0]
                    doff += 8
                if csize == 0xFFFFFFFF and doff + 8 <= len(data):
                    csize = struct.unpack_from("<Q", data, doff)[0]
                    doff += 8
                break
            off += 4 + hsz
    data_start = pos + 30 + nlen + elen
    return dict(name=name, method=method, csize=csize, usize=usize, crc=crc,
                data_start=data_start, header_pos=pos, flags=flags)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--parts-dir", default="/home/mony/petfinder/parts")
    ap.add_argument("--out", default="/home/mony/petfinder/data/train_images")
    ap.add_argument("--prefix", default="train_images/")
    ap.add_argument("--report", default="")
    args = ap.parse_args()

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    parts_dir = Path(args.parts_dir)

    # concatenate the parts we have into one contiguous buffer-ish reader
    files = sorted(parts_dir.glob("p*"))
    blobs = []
    total = 0
    for f in files:
        blobs.append((f.name, f.read_bytes()))
        total += len(blobs[-1][1])
    print(f"{len(blobs)} parts, {total/1e6:.0f} MB", flush=True)

    joined = b"".join(b for _, b in blobs)
    written = 0
    seen = set()
    pos = 0
    n = len(joined)
    while True:
        pos = joined.find(LOCAL_SIG, pos)
        if pos < 0 or pos + 30 > n:
            break
        h = parse_local_header(joined, pos)
        if h is None:
            pos += 1
            continue
        name = h["name"]
        if name in seen:
            pos += 1
            continue
        seen.add(name)
        end = h["data_start"] + h["csize"]
        if end > n:
            # incomplete entry: stop, everything after it is unavailable
            break
        if args.prefix and args.prefix not in name:
            pos = end
            continue
        raw = joined[h["data_start"]:end]
        crc = h["crc"]
        if crc == 0xFFFFFFFF:
            # data descriptor follows the payload
            dd = joined[end:end + 24]
            for cand in (dd[:16], dd[4:20], dd[8:24]):
                if len(cand) >= 16:
                    crc = struct.unpack_from("<I", cand, 0)[0]
                    break
        try:
            if h["method"] == 0:
                data = raw
            elif h["method"] == 8:
                data = zlib.decompress(raw, -15)
            else:
                pos = end
                continue
        except zlib.error:
            pos = end
            continue
        if zlib.crc32(data) & 0xFFFFFFFF != crc:
            pos = end
            continue
        target = out / os.path.basename(name)
        if not target.exists():
            target.write_bytes(data)
            written += 1
        pos = end

    print(f"entries seen: {len(seen)}  extracted: {written}", flush=True)
    print(f"images on disk: {len(list(out.glob('*.jpg')))}", flush=True)
    if args.report:
        Path(args.report).write_text("\n".join(sorted(seen)), encoding="utf-8")


if __name__ == "__main__":
    main()
