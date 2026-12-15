#!/usr/bin/env python
"""In-region change metric for no-op edit detection (plan-loop-fixes-2.md issue 2, Codex review 2026-12-15).

change(start, cand, region) -> {"dl": mean |ΔL| after removing the median ΔL (tone shift), "de": mean |Δedges|}
measured on the INTERIOR of the allowed region (shrunk by the feather band so restore() blending is not counted).
Region None = whole panel. Run as a script to print it for every labelled edit candidate of trials 3+4.
"""
import json
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).parent))
from region_diff import L, edges  # noqa: E402


def change(start, cand, region=None, band=0.02, size=(768, 512)):
    a, b = L(start, size), L(cand, size)
    W, H = size
    if region:
        x0, y0, x1, y1 = region
        x0, y0, x1, y1 = (int((x0 + band) * W), int((y0 + band) * H), int((x1 - band) * W), int((y1 - band) * H))
        if x1 - x0 < 8 or y1 - y0 < 8:
            x0, y0, x1, y1 = int(region[0] * W), int(region[1] * H), int(region[2] * W), int(region[3] * H)
        a, b = a[y0:y1, x0:x1], b[y0:y1, x0:x1]
    d = b - a
    dl = np.abs(d - np.median(d))
    de = np.abs(edges(b) - edges(a))
    return {"dl": round(float(dl.mean()), 3), "de": round(float(de.mean()), 3)}


def main():
    rows = []
    for f in ["notes/figures/loop-trial3-human.jsonl", "notes/figures/loop-trial4-human.jsonl"]:
        H = {json.loads(l)["image"]: json.loads(l) for l in open(f)}
        for log in sorted(set(Path(h["image"]).parent / "loop.jsonl" for h in H.values())):
            recs = [json.loads(l) for l in open(log)]
            st = next(r for r in recs if r["event"] == "start")
            for r in recs:
                if r["event"] != "candidate" or r["action"]["kind"] != "edit" or r["image"] not in H:
                    continue
                reg = ((r.get("tone") or {}).get("restored") or [None])[0]
                m = change(st["image"], r["image"], reg)
                rows.append({"image": r["image"], "instr": r["instruction"], "human_good": H[r["image"]]["human_good"],
                             "note": H[r["image"]].get("note", ""), "region": bool(reg), **m})
    rows.sort(key=lambda r: r["de"])
    for r in rows:
        print(f"de={r['de']:6.3f} dl={r['dl']:6.3f} reg={r['region']!s:5} H={r['human_good']!s:5} "
              f"{r['instr'][:38]:38s} {r['note'][:40]}")
    Path("runs/noop-metric.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))


if __name__ == "__main__":
    main()
