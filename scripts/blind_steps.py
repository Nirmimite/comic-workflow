#!/usr/bin/env python
"""Blind per-step label sheets for a move comparison (layered panels Phase 2, notes/plan-layered-panels.md).

  blind_steps.py --root runs/layers/s2/phase2 --arms layers-none blend --start START.png [--seed 20261216]

For every step i found as <root>/<arm>/r1-<i>-s*.png: all candidates of all arms are shuffled (fixed seed) and lettered
i.A, i.B, ...; <root>/blind-step<i>.png shows START + the lettered candidates, <root>/blind-step<i>-zoom.png the same
crop around the union of the judge boxes in START + a margin (seams, halos, the hole a moved character leaves).
Key: <root>/blind-key.json (do not open while labelling).
"""
import argparse
import json
import random
import re
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent


def grid(tiles, cols, tw, th, out):
    rows = (len(tiles) + cols - 1) // cols
    sh = Image.new("RGB", (cols * (tw + 8), rows * (th + 26)), "white")
    d = ImageDraw.Draw(sh)
    for i, (lab, im) in enumerate(tiles):
        x, y = (i % cols) * (tw + 8), (i // cols) * (th + 26)
        sh.paste(im.resize((tw, th)), (x, y + 22))
        d.text((x + 4, y + 4), lab, fill="black")
    sh.save(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True)
    ap.add_argument("--arms", nargs="+", required=True)
    ap.add_argument("--start", required=True)
    ap.add_argument("--seed", type=int, default=20261216)
    a = ap.parse_args()
    root = Path(a.root).resolve()
    start = Image.open(a.start).convert("RGB")
    W, H = start.size
    steps = sorted({int(re.match(r"r1-(\d+)-s", p.name).group(1)) for arm in a.arms
                    for p in (root / arm).glob("r1-*-s*.png") if re.fullmatch(r"r1-\d+-s\d+\.png", p.name)})
    loc = Path(a.start).with_suffix(".locate.json")
    if loc.exists():  # crop for the zoom sheet: union of the character boxes in START + 0.06
        bx = [c["box"] for c in json.loads(loc.read_text())["chars"]]
        z = (max(0, min(b[0] for b in bx) - .06), max(0, min(b[1] for b in bx) - .06),
             min(1, max(b[2] for b in bx) + .06), 1.0)
    else:
        z = (0, 0.3, 1, 1)
    zb = (int(z[0] * W), int(z[1] * H), int(z[2] * W), int(z[3] * H))
    rng = random.Random(a.seed)
    key = {}
    for i in steps:
        c = sorted(str(p.relative_to(ROOT)) for arm in a.arms for p in (root / arm).glob(f"r1-{i}-s*.png")
                   if re.fullmatch(rf"r1-{i}-s\d+\.png", p.name))
        rng.shuffle(c)
        tiles = [("START", start)]
        for j, p in enumerate(c):
            lab = f"{i}.{chr(65 + j)}"
            key[lab] = p
            tiles.append((lab, Image.open(ROOT / p).convert("RGB")))
        grid(tiles, 3, 576, 384, root / f"blind-step{i}.png")
        zt = [(lab, im.crop(zb)) for lab, im in tiles]
        zw, zh = zb[2] - zb[0], zb[3] - zb[1]
        grid(zt, 2, 760, int(760 * zh / zw), root / f"blind-step{i}-zoom.png")
        print(f"[blind] step {i}: {len(c)} candidates -> {root / f'blind-step{i}.png'}")
    (root / "blind-key.json").write_text(json.dumps(key, indent=1))


if __name__ == "__main__":
    main()
