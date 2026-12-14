#!/usr/bin/env python
"""Darken a panel's graphite tone toward the published art: a gamma curve on Lab lightness, with the paper range
protected, gamma chosen per image to minimise eval/score.py's tone_dist against the reference crops (data/refs).
Colour (a, b) is kept, so the warm paper tint stays. Deterministic and cheap; it changes tone only, not drawing.
History: full histogram matching (v1) reached lower tone_dist but stretched paper grain into blotches; a slope-capped
LUT (v2) removed the blotches and most of the effect.

  tone_match.py IN.png [IN2.png ...] --out DIR
Prints tone_dist (score.py's metric) before -> after for each file and writes DIR/<stem>__tone.png.
"""
import argparse
from pathlib import Path

import numpy as np
import yaml
from PIL import Image
from skimage.color import lab2rgb, rgb2lab

ROOT = Path(__file__).resolve().parent.parent


def lab(im):
    return rgb2lab(np.asarray(im.convert("RGB"), dtype=float) / 255.0)


def tone_hist(im):  # identical to eval/score.py
    l = rgb2lab(np.asarray(im.convert("RGB").resize((256, 256))) / 255.0)
    h, _ = np.histogram(l[..., 0], bins=32, range=(0, 100))
    return h / h.sum()


def refs():
    cov = yaml.safe_load((ROOT / "data/coverage.yaml").read_text())
    ims = [Image.open(ROOT / "data/refs" / f"{n}.png") for c in ("panda", "dragon") for n in cov["refs"][c]]
    pooled = np.concatenate([lab(i.resize((512, 512)))[..., 0].ravel() for i in ims])
    return np.sort(pooled), np.mean([tone_hist(i) for i in ims], axis=0)


def curve(im, g, paper_lo=82.0, paper_hi=94.0):
    """Darken drawn tones with a gamma curve (L' = 100 (L/100)^g) while blending back to the original lightness in the
    paper range (smoothstep paper_lo..paper_hi), so paper grain is never stretched into blotches."""
    L = lab(im)
    l = L[..., 0]
    t = np.clip((l - paper_lo) / (paper_hi - paper_lo), 0, 1)
    w = t * t * (3 - 2 * t)
    L[..., 0] = w * l + (1 - w) * 100 * (l / 100) ** g
    return Image.fromarray((np.clip(lab2rgb(L), 0, 1) * 255).astype(np.uint8))


def match(im, ref_tone, gammas=np.arange(1.0, 2.61, 0.1)):
    """Pick the gamma that minimises score.py's tone_dist against the reference art (computed on a 256px copy)."""
    small = im.resize((256, int(256 * im.height / im.width)))
    best = min(gammas, key=lambda g: np.abs(tone_hist(curve(small, g)) - ref_tone).sum())
    return curve(im, best), float(best)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("inputs", nargs="+")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    ref_sorted, ref_tone = refs()
    for p in map(Path, a.inputs):
        im = Image.open(p).convert("RGB")
        res, g = match(im, ref_tone)
        d0 = float(np.abs(tone_hist(im) - ref_tone).sum())
        d1 = float(np.abs(tone_hist(res) - ref_tone).sum())
        res.save(out / f"{p.stem}__tone.png")
        print(f"{p.name}: tone_dist {d0:.3f} -> {d1:.3f} (gamma {g:.1f}, paper protected)")


if __name__ == "__main__":
    main()
