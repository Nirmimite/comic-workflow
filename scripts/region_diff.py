#!/usr/bin/env python
"""Outside-region change metrics for edit-loop candidates (plan-loop-fixes.md fix 1, Codex review 2026-12-14).

For each candidate in runs/<trial>/*/loop.jsonl, the ALLOWED region is where the instruction may change pixels:
  scale/zoom/move  old box ∪ new box of the target character (+margin)
  face             target character box (+margin)
  edit naming a character's face/expression  that character's box (+margin)
  other edits      none (whole panel allowed) -> metrics not computed
Outside it (minus a feather band) we report, start vs candidate:
  l_mean, l_p95   |ΔL| (Lab lightness, both images blurred 3 px) — tone / smear changes
  e_mean, e_p95   |Δedges| (Sobel magnitude of L, blurred) — drawing-structure changes (redrawn props, stubs)
No thresholds here: they are calibrated per operation on labelled candidates (scripts/loop_calibrate.py).

  region_diff.py runs/loop-trial3 [--margin 0.04 --band 0.02]  -> runs/loop-trial3/region_diff.jsonl
"""
import argparse
import json
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

EXPR = ("look", "smile", "eyes", "frown", "surprised", "worried", "angry", "sweat", "happy", "sad")


def L(path, size):
    im = np.asarray(Image.open(path).convert("RGB").resize(size, Image.BILINEAR))
    lab = cv2.cvtColor(im, cv2.COLOR_RGB2LAB).astype(np.float32)
    return cv2.GaussianBlur(lab[..., 0] * (100 / 255), (0, 0), 3)


def edges(l):
    gx, gy = cv2.Sobel(l, cv2.CV_32F, 1, 0), cv2.Sobel(l, cv2.CV_32F, 0, 1)
    return cv2.GaussianBlur(np.hypot(gx, gy), (0, 0), 2)


def allowed(rec, start_boxes, margin):
    act, who = rec["action"], rec["action"].get("who")
    k = act["kind"]
    boxes = []
    if k in ("scale", "zoom", "move", "face"):
        boxes = [start_boxes.get(who)] + ([rec.get("boxes", {}).get(who)] if k != "face" else [])
    elif who and any(w in rec["instruction"].lower() for w in EXPR):
        boxes = [start_boxes.get(who), rec.get("boxes", {}).get(who)]
    boxes = [b for b in boxes if b]
    if not boxes:
        return None
    return [(max(0, b[0] - margin), max(0, b[1] - margin), min(1, b[2] + margin), min(1, b[3] + margin)) for b in boxes]


def metrics(start, cand, regions, band, size=(768, 512)):
    a, b = L(start, size), L(cand, size)
    W, H = size
    m = np.ones((H, W), np.uint8)  # 1 = outside (checked)
    bp = int(band * max(W, H))
    for r in regions:
        m[max(0, int(r[1] * H) - bp):int(r[3] * H) + bp, max(0, int(r[0] * W) - bp):int(r[2] * W) + bp] = 0
    sel = m.astype(bool)
    if sel.sum() < 0.05 * m.size:
        return None
    dl, de = np.abs(a - b)[sel], np.abs(edges(a) - edges(b))[sel]
    return {"l_mean": round(float(dl.mean()), 3), "l_p95": round(float(np.percentile(dl, 95)), 3),
            "e_mean": round(float(de.mean()), 3), "e_p95": round(float(np.percentile(de, 95)), 3),
            "outside_frac": round(float(sel.mean()), 3)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("trial")
    ap.add_argument("--margin", type=float, default=0.04)
    ap.add_argument("--band", type=float, default=0.02)
    a = ap.parse_args()
    out = []
    for log in sorted(Path(a.trial).glob("*/loop.jsonl")):
        recs = [json.loads(l) for l in open(log)]
        st = next(r for r in recs if r["event"] == "start")
        for r in recs:
            if r["event"] != "candidate":
                continue
            reg = allowed(r, st["boxes"], a.margin)
            row = {"run": log.parent.name, "image": r["image"], "step": r["step"], "kind": r["action"]["kind"],
                   "instruction": r["instruction"], "judge_pass": r["pass"], "regions": reg}
            if reg:
                row.update(metrics(st["image"], r["image"], reg, a.band) or {})
            out.append(row)
    p = Path(a.trial) / "region_diff.jsonl"
    p.write_text("".join(json.dumps(o) + "\n" for o in out))
    print(f"{len(out)} candidates -> {p}")
    for o in out:
        if "l_mean" in o:
            print(f"{o['run']:10s} s{o['step']:<2} {o['kind']:5s} pass={o['judge_pass']!s:5s} "
                  f"L {o['l_mean']:.2f}/{o['l_p95']:.2f}  E {o['e_mean']:.2f}/{o['e_p95']:.2f}  {Path(o['image']).name}")


if __name__ == "__main__":
    main()
