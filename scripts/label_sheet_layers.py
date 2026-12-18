#!/usr/bin/env python
"""Neutral labelling sheet for make_layered.py runs: per panel, the target and the 4 green source images per
character, no pick results (notes/plan-layered-pick-validation.md). Usage: label_sheet_layers.py SPEC OUT_DIR"""
import sys
from pathlib import Path

import yaml
from PIL import Image, ImageDraw

spec, out = yaml.safe_load(open(sys.argv[1])), Path(sys.argv[2])
for p in spec["panels"]:
    d = out / p["id"]
    tgt = Image.open(d / "target" / f"{p['id']}__s{p['target_seed']}.png").convert("RGB")
    th = 360
    tgt = tgt.resize((int(tgt.width * th / tgt.height), th))
    rows = []
    for who in p["layers"]:
        ims = [Image.open(d / "green" / f"{p['id']}-{who}-green__s{s}.png").convert("RGB").resize((360, 360))
               for s in spec.get("layer_seeds", [1, 2, 3, 4])]
        rows.append((who, ims))
    W = max(tgt.width, 4 * 368) + 10
    sh = Image.new("RGB", (W, th + 30 + len(rows) * 398), "white")
    g = ImageDraw.Draw(sh)
    g.text((5, 2), f"{p['id']}  target", fill="black")
    sh.paste(tgt, (5, 18))
    y = th + 30
    for who, ims in rows:
        for i, im in enumerate(ims):
            g.text((5 + i * 368, y), f"{who} s{i + 1}", fill="black")
            sh.paste(im, (5 + i * 368, y + 16))
        y += 398
    sh.save(d / "label-sheet.png")
    print(d / "label-sheet.png")
