#!/usr/bin/env python
"""Cut teacher-model sheets into cells, clean them up, and queue every cell for human approval.

Input : data/incoming/openrouter/<model>/*.png (+ .json from openrouter_gen.py) and data/incoming/codex/*.png
Output: data/incoming/cells/<origin>/<job-id>__c<k>.png + .json with:
        cell description, draft caption (trigger words + description), source sheet, crop box, postprocess, approved: null.
Steps per sheet:
  1. split at the widest blank gap near the middle (falls back to exact halves),
  2. trim plain margins (rows/cols that match the corner colour with low variance), so Hunyuan's paper "cards" and
     empty gutters go, then inset 1.5% to drop card edges,
  3. map colours to monochrome warm paper (grey -> reference paper tint), so tinted sources (Hunyuan) match the comic.
Singles are only tone-mapped. Never overwrites a cell that already has an approval decision.
"""
import json
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
INC = ROOT / "data/incoming"
CELLS = INC / "cells"
TRIG = {"panda": "dvpnda", "dragon": "vbdrgn"}


def paper_rgb() -> np.ndarray:
    """Mean colour of the brightest 20% of pixels across the reference crops = the comic's paper tone."""
    px = []
    for p in (ROOT / "data/refs").glob("*.png"):
        a = np.asarray(Image.open(p).convert("RGB"), dtype=float).reshape(-1, 3)
        l = a.mean(1)
        px.append(a[l >= np.quantile(l, 0.8)])
    return np.concatenate(px).mean(0)


PAPER = paper_rgb()


def split_at(dark: np.ndarray) -> int:
    n = len(dark)
    lo, hi = int(n * 0.3), int(n * 0.7)
    seg = dark[lo:hi]
    ok = seg <= seg.min() + 0.002
    best, run, start = (0, n // 2 - lo), 0, 0
    for i, v in enumerate(ok):
        if v:
            if run == 0:
                start = i
            run += 1
            if run > best[0]:
                best = (run, start + run // 2)
        else:
            run = 0
    return lo + best[1] if best[0] >= 4 else n // 2


def trim(im: Image.Image) -> tuple[Image.Image, tuple]:
    a = np.asarray(im.convert("RGB"), dtype=float)
    h, w, _ = a.shape
    corner = np.median(np.concatenate([a[:8, :8].reshape(-1, 3), a[:8, -8:].reshape(-1, 3),
                                       a[-8:, :8].reshape(-1, 3), a[-8:, -8:].reshape(-1, 3)]), 0)
    diff = np.abs(a - corner).sum(2)
    rows = np.where((diff > 18).mean(1) > 0.02)[0]
    cols = np.where((diff > 18).mean(0) > 0.02)[0]
    if len(rows) < h * 0.3 or len(cols) < w * 0.3:
        return im, (0, 0, w, h)
    t, b, l, r = rows[0], rows[-1] + 1, cols[0], cols[-1] + 1
    ih, iw = int((b - t) * 0.015), int((r - l) * 0.015)
    box = (l + iw, t + ih, r - iw, b - ih)
    return im.crop(box), box


def strip_gutter(im: Image.Image, gutter_l: float) -> tuple:
    """Drop edge rows/cols that are gutter-coloured (as light as the sheet border, little ink), scanning inward from
    each side up to 12%. Fixes fallback cuts that straddle a light gutter next to a darker paper card."""
    a = np.asarray(im.convert("L"), dtype=float)
    h, w = a.shape
    def is_g(v):
        return np.median(v) >= gutter_l - 6 and (v < gutter_l - 40).mean() < 0.01
    l, r, t, b = 0, w, 0, h
    while l < w * 0.12 and is_g(a[:, l]): l += 1
    while w - r < w * 0.12 and is_g(a[:, r - 1]): r -= 1
    while t < h * 0.12 and is_g(a[t]): t += 1
    while h - b < h * 0.12 and is_g(a[b - 1]): b -= 1
    return (l, t, r, b)


def tone_map(im: Image.Image) -> Image.Image:
    g = np.asarray(im.convert("L"), dtype=float) / 255.0
    g = g / max(np.quantile(g, 0.98), 1e-3)  # bring the paper up to full brightness before tinting
    out = np.clip(g[..., None] * PAPER[None, None, :], 0, 255).astype(np.uint8)
    return Image.fromarray(out)


def regions(img: Image.Image):
    for it in (3, 6, 10, 16):  # card sheets with hairline gutters need a stronger opening to separate the cards
        r = _regions(img, it)
        if r:
            return r
    return None


def _regions(img: Image.Image, open_iter: int):
    """Find the 4 cell regions as connected components, one per quadrant; None if that fails.
    Card sheets (Hunyuan: grey cards fill most of the page) -> each card is a component; crop inside the card.
    Ink sheets (white cells on white paper, or no gutters) -> dilate the ink so each drawing is one blob; pad it."""
    from scipy import ndimage
    a = np.asarray(img.convert("L"), dtype=float)
    H, W = a.shape
    ring = np.concatenate([a[:10].ravel(), a[-10:].ravel(), a[:, :10].ravel(), a[:, -10:].ravel()])
    mask = a < np.median(ring) - 12
    cards = mask.mean() > 0.4
    if cards:
        mask = ndimage.binary_opening(mask, iterations=open_iter)  # cut thin bridges across narrow gutters
    else:
        mask = ndimage.binary_dilation(mask, iterations=max(8, W // 60))
    lab, n = ndimage.label(mask)
    if n < 4:
        return None
    sizes = ndimage.sum(np.ones_like(a), lab, index=range(1, n + 1))
    big = [i + 1 for i in np.argsort(sizes)[::-1][:4] if sizes[i] > 0.02 * W * H]
    if len(big) != 4:
        return None
    out = {}
    for lbl, sl in zip(range(1, n + 1), ndimage.find_objects(lab)):
        if lbl not in big:
            continue
        t, b, l, r = sl[0].start, sl[0].stop, sl[1].start, sl[1].stop
        q = (int((t + b) / 2 > H / 2), int((l + r) / 2 > W / 2))  # (row, col) quadrant of the centre
        if q in out:
            return None
        if cards:  # inset to drop the card edge (+ the opening's erosion margin)
            ih, iw = int((b - t) * 0.015) + open_iter, int((r - l) * 0.015) + open_iter
            box = (l + iw, t + ih, r - iw, b - ih)
        else:  # breathing room around the drawing, but never past the quadrant
            ph, pw = int(H * 0.02), int(W * 0.02)
            qx0, qx1 = (0, W // 2) if q[1] == 0 else (W // 2, W)
            qy0, qy1 = (0, H // 2) if q[0] == 0 else (H // 2, H)
            box = (max(qx0, l - pw), max(qy0, t - ph), min(qx1, r + pw), min(qy1, b + ph))
        out[q] = box
    if len(out) != 4:
        return None
    return [out[(0, 0)], out[(0, 1)], out[(1, 0)], out[(1, 1)]], ("cards" if cards else "ink")


def cells_of(img: Image.Image, meta: dict):
    if meta.get("kind") != "sheet":
        yield 0, img, (0, 0, *img.size), "single"
        return
    found = regions(img)
    if found:
        for k, box in enumerate(found[0], 1):
            yield k, img.crop(box), box, f"regions-{found[1]}"
        return
    a = np.asarray(img.convert("L"), dtype=float)
    # "Blank" = as light as the sheet's own border/gutter colour. A fixed threshold fails on Hunyuan sheets, whose
    # cells are grey paper cards (~205) on a cream gutter (~235): big empty card areas looked like gutters.
    ring = np.concatenate([a[:10].ravel(), a[-10:].ravel(), a[:, :10].ravel(), a[:, -10:].ravel()])
    dark = a < min(200, np.median(ring) - 12)
    x, y = split_at(dark.mean(0)), split_at(dark.mean(1))
    W, H = img.size
    for k, box in enumerate([(0, 0, x, y), (x, 0, W, y), (0, y, x, H), (x, y, W, H)], 1):
        c0 = img.crop(box)
        g0 = strip_gutter(c0, float(np.median(np.concatenate([a[:10].ravel(), a[-10:].ravel(), a[:, :10].ravel(), a[:, -10:].ravel()]))))
        c, inner = trim(c0.crop(g0))
        inner = (g0[0] + inner[0], g0[1] + inner[1], g0[0] + inner[2], g0[1] + inner[3])
        yield k, c, (box[0] + inner[0], box[1] + inner[1], box[0] + inner[2], box[1] + inner[3]), "fallback-halves (check edges)"


def single_desc(prompt: str) -> str:
    """Fallback caption text for singles without `cells`: the View / Pose / Expression lines of the prompt."""
    keep = []
    for line in prompt.splitlines():
        for key in ("Shot:", "Shot/View:", "Pose/action:", "Expression:"):
            if line.startswith(key):
                keep.append(line.split(":", 1)[1].strip().rstrip("."))
    return ", ".join(keep).replace(". View: ", ", ").replace("View: ", "")


def main():
    n_new = n_keep = 0
    sources = [(p, json.loads(p.with_suffix(".json").read_text())) for p in sorted(INC.glob("openrouter/*/*.png"))
               if p.with_suffix(".json").exists()]
    for p in sorted((INC / "codex").glob("*.png")):  # Codex drops: reuse the bake-off/batch job meta by id
        job = next((json.loads(l) for f in [*(ROOT / "data/prompts/openrouter").glob("*.jsonl"), *(ROOT / "data/prompts/codex").glob("*.jsonl")]
                    for l in open(f)
                    if json.loads(l)["id"] == p.stem), None)
        if job:
            sources.append((p, {**job, "model": "codex-gpt-image", "origin": "codex-gpt-image", "cost_usd": 0.0}))
    from licence_gate import load_terms
    terms = load_terms()
    missing = sorted({f"{meta.get('model')!r} ({p.name})" for p, meta in sources if meta.get("model") not in terms})
    if missing:  # preflight the whole batch before any cell is written
        raise SystemExit("licence gate: no entry in data/source-terms.yaml for " + ", ".join(missing))
    for m in sorted({meta["model"] for _, meta in sources if terms[meta["model"]].get("train") != "allowed"}):
        print(f"note: {m} is '{terms[m].get('train')}' for training; its cells can be reviewed and used for "
              "evaluation, but build_data_A5.py will refuse them")
    for p, meta in sources:
        img = Image.open(p).convert("RGB")
        origin = meta.get("origin", p.parent.name)
        for k, cell, box, method in cells_of(img, meta):
            dst = CELLS / origin / f"{meta['id']}__c{k}.png"
            js = dst.with_suffix(".json")
            if js.exists() and json.loads(js.read_text()).get("approved") is not None:
                n_keep += 1
                continue
            dst.parent.mkdir(parents=True, exist_ok=True)
            tone_map(cell).save(dst)
            desc = (meta.get("cells") or [""])[k - 1 if k else 0] if meta.get("cells") else single_desc(meta.get("prompt", ""))
            if meta["char"] == "duo":  # two-shot descriptions already name both triggers in left/right order
                caption = f"{desc}, dpvdstyle, no text"
            else:
                caption = f"{TRIG[meta['char']]}, dpvdstyle, {desc}, no text" if desc else f"{TRIG[meta['char']]}, dpvdstyle, no text"
            js.write_text(json.dumps({
                "file": str(dst.relative_to(ROOT)), "char": meta["char"], "origin": origin, "model": meta.get("model"),
                "job": meta["id"], "cell": k, "cell_text": desc, "caption": caption, "source_file": str(p.relative_to(ROOT)),
                "crop_box": list(map(int, box)), "crop_method": method, "size": list(cell.size), "postprocess": ["split", "trim", "tone-map-to-ref-paper"],
                "cost_usd_per_cell": round(meta.get("cost_usd", 0) / (4 if meta.get("kind") == "sheet" else 1), 4),
                "approved": None}, indent=2))
            n_new += 1
    print(f"cells written: {n_new}, kept (already reviewed): {n_keep}, sources: {len(sources)}")


if __name__ == "__main__":
    main()
