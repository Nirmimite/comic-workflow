#!/usr/bin/env python
"""Exactness check for layer-move candidates (notes/plan-layered-panels.md): each candidate must equal the pure
recomposite of its placed RGBA layers (loop.jsonl tone.placed) over the manifest's toned plate.
  check_layer_exact.py <loop dir> <manifest.json>   -> per candidate: max |diff|, pixels with diff > 2, and the bbox
"""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from tone_match import curve  # noqa: E402

d, man = Path(sys.argv[1]), json.loads(Path(sys.argv[2]).read_text())
plate = Image.open(man["plate"]).convert("RGB")
g = man["plate_tone"]["gamma"]
plate = (curve(plate, g) if abs(g - 1.0) > 1e-6 else plate).convert("RGBA")
for line in open(d / "loop.jsonl"):
    r = json.loads(line)
    if "pass" not in r or "image" not in r:
        continue
    c = plate.copy()
    for L in sorted(r["tone"]["placed"], key=lambda x: x["z"]):
        c = Image.alpha_composite(c, Image.open(L["rgba"]).convert("RGBA"))
    a = np.asarray(c.convert("RGB")).astype(int)
    b = np.asarray(Image.open(r["image"]).convert("RGB")).astype(int)
    df = np.abs(a - b).max(2)
    ys, xs = np.nonzero(df > 2)
    print(json.dumps({"image": r["image"], "max_abs_diff": int(df.max()), "px_diff_gt2": int(len(xs)),
                      "bbox_gt2": [int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())] if len(xs) else None,
                      "restored": r["tone"].get("restored")}))
