#!/usr/bin/env python3
"""Rotate specific files in C2 blue green yellow fixed 90 degrees left (CCW) in place,
re-saving within the 100-300KB target range."""

import os
from PIL import Image

FOLDER = "/Users/oliviaabsey-allen/Downloads/C2 blue green yellow fixed"
TARGET_MIN = 100 * 1024
TARGET_MAX = 300 * 1024

DUPLICATE_SUFFIXES = {2130, 2133, 2134, 2135, 2136, 2179}
names = []
for n in range(2127, 2192):
    if n in DUPLICATE_SUFFIXES:
        names.append(f"IMG_{n} 2.jpg")
    else:
        names.append(f"IMG_{n}.jpg")


def save_within_target_size(img, out_path):
    lo, hi = 40, 95
    best_bytes = None
    best_quality = None
    while lo <= hi:
        mid = (lo + hi) // 2
        img.save(out_path, "JPEG", quality=mid, optimize=True)
        size = os.path.getsize(out_path)
        if TARGET_MIN <= size <= TARGET_MAX:
            return mid, size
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


for name in names:
    path = os.path.join(FOLDER, name)
    if not os.path.exists(path):
        print(f"MISSING: {name}")
        continue
    img = Image.open(path)
    img = img.rotate(90, expand=True)  # 90 degrees left (counterclockwise)
    quality, size = save_within_target_size(img, path)
    print(f"{name:20s} q={quality:3d} size={size/1024:6.1f}KB dims={img.size}")

print(f"\nDone: {len(names)} files targeted.")
