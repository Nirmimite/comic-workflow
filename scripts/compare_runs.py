#!/usr/bin/env python
"""Determinism check: compare images with the same (scenario, seed) in two eval runs, pixel by pixel.

  compare_runs.py runs/<old> runs/<new> [--json out.json]

Prints, per shared image, whether the decoded RGB pixels are identical, plus max and mean absolute difference (0-255)
and the share of pixels that differ; then a summary line. Images only present in one run are ignored.
"""
import argparse, json
from pathlib import Path

import numpy as np
from PIL import Image

ap = argparse.ArgumentParser()
ap.add_argument("old")
ap.add_argument("new")
ap.add_argument("--json")
a = ap.parse_args()
old, new = Path(a.old) / "out", Path(a.new) / "out"
rows = []
for p in sorted(old.glob("*__s*.png")):
    q = new / p.name
    if not q.is_file():
        continue
    x = np.asarray(Image.open(p).convert("RGB"), dtype=np.int16)
    y = np.asarray(Image.open(q).convert("RGB"), dtype=np.int16)
    if x.shape != y.shape:
        rows.append({"image": p.name, "identical": False, "shape_old": x.shape, "shape_new": y.shape}); continue
    d = np.abs(x - y)
    rows.append({"image": p.name, "identical": bool(d.max() == 0), "max_abs": int(d.max()),
                 "mean_abs": round(float(d.mean()), 4), "px_differ": round(float((d.max(axis=2) > 0).mean()), 6)})
for r in rows:
    print(json.dumps(r))
n_id = sum(r["identical"] for r in rows)
summary = {"old": Path(a.old).name, "new": Path(a.new).name, "shared": len(rows), "identical": n_id,
           "max_abs_max": max((r.get("max_abs", 255) for r in rows), default=None),
           "mean_abs_max": max((r.get("mean_abs", 255.0) for r in rows), default=None)}
print(json.dumps(summary))
if a.json:
    Path(a.json).write_text(json.dumps({"summary": summary, "rows": rows}, indent=2))
