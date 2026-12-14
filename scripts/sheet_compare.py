#!/usr/bin/env python
"""Side-by-side eval sheet: sheet_compare.py SEED OUT.png LABEL=RUN_GLOB [LABEL=RUN_GLOB ...] (one column per run)."""
import glob
import sys
from pathlib import Path
from PIL import Image, ImageDraw
seed, out, specs = sys.argv[1], sys.argv[2], sys.argv[3:]
runs = [(s.split("=", 1)[0], sorted(glob.glob(s.split("=", 1)[1]))[-1]) for s in specs]
ids = sorted(p.name.split("__")[0] for p in Path(runs[0][1], "out").glob(f"*__s{seed}.png"))
T = 200
sheet = Image.new("RGB", (T * len(runs) + 150, T * len(ids) + 24), "white")
d = ImageDraw.Draw(sheet)
for j, (n, _) in enumerate(runs):
    d.text((150 + j * T + 5, 5), n, fill="black")
for i, e in enumerate(ids):
    d.text((3, 24 + i * T + T // 2), e[:24], fill="black")
    for j, (n, r) in enumerate(runs):
        im = Image.open(f"{r}/out/{e}__s{seed}.png").convert("RGB")
        im.thumbnail((T - 4, T - 4))
        sheet.paste(im, (150 + j * T + 2, 24 + i * T + 2))
sheet.save(out)
print(out, sheet.size)
