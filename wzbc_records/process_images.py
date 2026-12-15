#!/usr/bin/env python3
"""Resize images so the long edge is 1600px, compress to ~100-300KB,
apply EXIF-based rotation correction, and save into a "<folder> fixed" directory."""

import glob
import os
import sys
from PIL import Image, ImageOps

LONG_EDGE = 1600
TARGET_MIN = 100 * 1024
TARGET_MAX = 300 * 1024

SOURCE_FOLDERS = [
    "/Users/oliviaabsey-allen/Downloads/C1 red blue orange",
    "/Users/oliviaabsey-allen/Downloads/C2 blue green yellow",
    "/Users/oliviaabsey-allen/Downloads/D1 Indigo purple pink  ",
]


def resize_long_edge(img, long_edge):
    w, h = img.size
    if w >= h:
        new_w = long_edge
        new_h = round(h * (long_edge / w))
    else:
        new_h = long_edge
        new_w = round(w * (long_edge / h))
    return img.resize((new_w, new_h), Image.LANCZOS)


def save_within_target_size(img, out_path):
    """Binary-search JPEG quality until file size lands in [TARGET_MIN, TARGET_MAX]
    (or the closest achievable quality)."""
    lo, hi = 40, 95
    best_bytes = None
    best_quality = None
    while lo <= hi:
        mid = (lo + hi) // 2
        img.save(out_path, "JPEG", quality=mid, optimize=True)
        size = os.path.getsize(out_path)
        if TARGET_MIN <= size <= TARGET_MAX:
            return mid, size
        # Track closest-to-range result seen so far as a fallback.
        if best_bytes is None or abs(size - (TARGET_MIN + TARGET_MAX) // 2) < abs(
            best_bytes - (TARGET_MIN + TARGET_MAX) // 2
        ):
            best_bytes = size
            best_quality = mid
        if size > TARGET_MAX:
            hi = mid - 1
        else:
            lo = mid + 1
    img.save(out_path, "JPEG", quality=best_quality, optimize=True)
    return best_quality, os.path.getsize(out_path)


def process_folder(folder):
    out_folder = folder.rstrip() + " fixed"
    os.makedirs(out_folder, exist_ok=True)

    files = sorted(
        glob.glob(os.path.join(folder, "*.jpg"))
        + glob.glob(os.path.join(folder, "*.JPG"))
        + glob.glob(os.path.join(folder, "*.jpeg"))
        + glob.glob(os.path.join(folder, "*.JPEG"))
    )

    print(f"\n=== {os.path.basename(folder)}: {len(files)} images ===")
    undersized = []
    for f in files:
        img = Image.open(f)
        img = ImageOps.exif_transpose(img)  # correct rotation using EXIF orientation
        img = img.convert("RGB")
        img = resize_long_edge(img, LONG_EDGE)

        out_path = os.path.join(out_folder, os.path.basename(f))
        quality, size = save_within_target_size(img, out_path)
        flag = ""
        if size < TARGET_MIN or size > TARGET_MAX:
            flag = "  <-- outside 100-300KB target"
            undersized.append((os.path.basename(f), size))
        print(f"{os.path.basename(f):30s} q={quality:3d} size={size/1024:6.1f}KB{flag}")

    if undersized:
        print(f"\n{len(undersized)} file(s) outside target range in {os.path.basename(folder)}:")
        for name, size in undersized:
            print(f"  {name}: {size/1024:.1f}KB")


if __name__ == "__main__":
    for folder in SOURCE_FOLDERS:
        process_folder(folder)
