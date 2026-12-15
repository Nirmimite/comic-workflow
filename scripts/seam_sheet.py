#!/usr/bin/env python
"""Close-up contact sheet of the composite region (old ∪ new box) for each two-shot candidate in a loop run,
for visual labelling (stubs and doubled props are invisible at 330 px). seam_sheet.py runs/move-exp/blend"""
import json, sys
from pathlib import Path
from PIL import Image, ImageDraw

run = Path(sys.argv[1])
recs = [json.loads(l) for l in open(run / "loop.jsonl")]
st = next(r for r in recs if r["event"] == "start")
by = {}
for r in recs:
    if r["event"] == "candidate":
        by.setdefault(r["step"], []).append(r)
for step, rs in by.items():
    who = rs[0]["action"].get("who")
    if rs[0]["action"]["kind"] not in ("move", "scale", "zoom") or who not in st["boxes"]:
        continue
    b0 = st["boxes"][who]
    boxes = [b0] + [r["boxes"].get(who, b0) for r in rs]
    reg = (max(0, min(b[0] for b in boxes) - .06), max(0, min(b[1] for b in boxes) - .06),
           min(1, max(b[2] for b in boxes) + .06), min(1, max(b[3] for b in boxes) + .06))
    ims = []
    for p in [st["image"]] + [r["image"] for r in rs]:
        im = Image.open(p).convert("RGB"); W, H = im.size
        c = im.crop((int(reg[0] * W), int(reg[1] * H), int(reg[2] * W), int(reg[3] * H)))
        c.thumbnail((520, 520)); ims.append(c)
    w, h = ims[0].size
    s = Image.new("RGB", (w * len(ims), h + 20), "white"); d = ImageDraw.Draw(s)
    for k, (c, lab) in enumerate(zip(ims, ["START"] + [f"{Path(r['image']).stem} pass={r['pass']}" for r in rs])):
        s.paste(c, (k * w, 20)); d.text((k * w + 4, 4), lab, fill="black")
    out = run / f"seam-step-{step}.png"; s.save(out); print(out)
