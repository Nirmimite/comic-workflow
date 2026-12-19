#!/usr/bin/env python
"""Layered panels (notes/plan-layered-panels.md, Codex-reviewed 2026-12-15).

  layers.py refs [--target T --prefix s2]
                                      crop the target's characters (default P3) into data/refs/<prefix>-{panda,dragon}.png
                                      (Phase 0/1 references); boxes from T.locate.json, made with judge.LOOP_JUDGE if missing
  layers.py matte <dir> [--t 10] [--key] [--glob G] [--sub S]
                                      border flood-fill matte for every <dir>/*__s*.png -> <dir>/mattes/*.png (L) and
                                      <dir>/mattes/sheet.png (each cut-out over black and over a checkerboard)

Matte: pixels whose Lab distance to the border's median colour is < t and that connect to the image border are
background; everything else (incl. a white face enclosed by an ink outline) is the character. Then close, keep the
components > 0.5% of the image, fill holes, feather 2 px. Logs per-image stats to <dir>/mattes/stats.jsonl.
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
P3 = ROOT / "runs/007-finish-v3/tone/007-p3-duo-new-paradigm__s1__op-s1__op-s1__tone.png"


def boxes_of(target: Path):
    lp = target.with_suffix(".locate.json")
    if not lp.exists():
        sys.path.insert(0, str(ROOT / "scripts"))
        from judge import LOOP_JUDGE, Judge
        r = Judge(LOOP_JUDGE).locate(target)
        lp.write_text(json.dumps({**r, "judge": LOOP_JUDGE}, indent=2))
        print(f"[layers] locate ({LOOP_JUDGE}) -> {lp}")
    return json.loads(lp.read_text())


def refs(target: Path = P3, prefix: str = "p3"):
    im = Image.open(target).convert("RGB")
    W, H = im.size
    for c in boxes_of(target)["chars"]:
        b, m = c["box"], 0.02
        box = (int(max(0, b[0] - m) * W), int(max(0, b[1] - m) * H), int(min(1, b[2] + m) * W), int(min(1, b[3] + m) * H))
        from cast import CAST
        out = CAST.refs_dir / f"{prefix}-{c['label']}.png"
        im.crop(box).save(out)
        print(f"[layers] ref {out} box={box}")


def matte(img: Image.Image, t: float = 10.0, key: bool = False):
    import cv2
    a = np.asarray(img.convert("RGB"))
    lab = cv2.cvtColor(a, cv2.COLOR_RGB2LAB).astype(np.float32)
    H, W = lab.shape[:2]
    border = np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]])
    ref = np.median(border, axis=0)
    near = (np.linalg.norm(lab - ref, axis=2) < t).astype(np.uint8)
    n, lab_cc = cv2.connectedComponents(near, connectivity=4)
    edge_ids = set(np.unique(np.concatenate([lab_cc[0], lab_cc[-1], lab_cc[:, 0], lab_cc[:, -1]]))) - {0}
    bg = np.isin(lab_cc, list(edge_ids)) & (near > 0)
    fg = (~bg).astype(np.uint8) * 255
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
    fg = cv2.morphologyEx(fg, cv2.MORPH_CLOSE, k, iterations=2)
    n, cc, st, _ = cv2.connectedComponentsWithStats(fg, connectivity=8)
    keep = np.zeros_like(fg)
    for i in range(1, n):
        if st[i, cv2.CC_STAT_AREA] > 0.005 * H * W:
            keep[cc == i] = 255
    cs, _ = cv2.findContours(keep, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)  # fill holes
    filled = np.zeros_like(keep)
    cv2.drawContours(filled, cs, -1, 255, -1)
    holes_bg = 0.0
    if key:  # Phase 0: dragon whiskers close loops against neck/hand -> enclosed background kept. On a flat grey key
        # (far from the white face / light belly) enclosed FLAT near-key regions are background too.
        L = lab[..., 0]
        sd = np.sqrt(np.maximum(cv2.blur(L * L, (7, 7)) - cv2.blur(L, (7, 7)) ** 2, 0))
        bsd = float(np.median(np.concatenate([sd[0], sd[-1], sd[:, 0], sd[:, -1]])))
        enc = ((near > 0) & (sd < max(3.0, 2.5 * bsd)) & (filled > 0)).astype(np.uint8)
        enc = cv2.morphologyEx(enc, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3)))
        n, cc, st, _ = cv2.connectedComponentsWithStats(enc, connectivity=4)
        for i in range(1, n):
            if st[i, cv2.CC_STAT_AREA] > 0.0005 * H * W:
                filled[cc == i] = 0
                holes_bg += st[i, cv2.CC_STAT_AREA] / (H * W)
    alpha = cv2.GaussianBlur(filled, (0, 0), 1.0)
    stats = {"t": t, "key": key, "enclosed_bg_frac": round(holes_bg, 4),"border_lab": [round(float(x), 1) for x in ref], "fg_frac": round(float((filled > 127).mean()), 4),
             "components": len(cs), "holes_filled_frac": round(float(((filled > 0) & (keep == 0)).mean()), 4),
             "touches_border": {s: bool(v) for s, v in (("top", filled[0].any()), ("bottom", filled[-1].any()),
                                                         ("left", filled[:, 0].any()), ("right", filled[:, -1].any()))}}
    return Image.fromarray(alpha), stats


def chroma_matte(img: Image.Image, g0: float = 6.0, g1: float = 22.0):
    """Green-key matte (Phase 0 v3): the art is monochrome, so greenness (128 - a* in OpenCV Lab) separates the key
    from every character pixel, enclosed pockets included. Soft alpha between g0 and g1; returns (alpha L, despilled
    RGBA layer, stats). Despill = the pixel's own lightness as grey (the characters carry no colour)."""
    import cv2
    a = np.asarray(img.convert("RGB"))
    lab = cv2.cvtColor(a, cv2.COLOR_RGB2LAB).astype(np.float32)
    H, W = lab.shape[:2]
    green = 128.0 - lab[..., 1]
    al = 1.0 - np.clip((green - g0) / (g1 - g0), 0, 1)
    m = (al > 0.5).astype(np.uint8)
    n, cc, st, _ = cv2.connectedComponentsWithStats(m, connectivity=8)
    keep = np.zeros_like(m)
    for i in range(1, n):
        if st[i, cv2.CC_STAT_AREA] > 0.002 * H * W:
            keep[cc == i] = 1
    keep = cv2.dilate(keep, np.ones((5, 5), np.uint8))  # keep soft edges of the kept components only
    al = al * keep
    grey = lab.copy()
    grey[..., 1:] = 128.0
    rgb = cv2.cvtColor(grey.astype(np.uint8), cv2.COLOR_LAB2RGB)
    alpha = (al * 255).astype(np.uint8)
    layer = Image.fromarray(np.dstack([rgb, alpha]), "RGBA")
    stats = {"mode": "chroma", "g0": g0, "g1": g1, "fg_frac": round(float((al > 0.5).mean()), 4),
             "soft_frac": round(float(((al > 0.02) & (al < 0.98)).mean()), 4),
             "key_green_median": round(float(np.median(green[al < 0.02])) if (al < 0.02).any() else 0.0, 1)}
    return Image.fromarray(alpha), layer, stats


def checker(size, n=24):
    W, H = size
    c = Image.new("RGB", size, (200, 60, 60))
    d = ImageDraw.Draw(c)
    for y in range(0, H, n):
        for x in range(0, W, n):
            if (x // n + y // n) % 2:
                d.rectangle((x, y, x + n - 1, y + n - 1), fill=(60, 160, 200))
    return c


def do_matte(d: Path, t: float, key: bool = False, glob: str = "*__s?.png", sub: str = "mattes", chroma: bool = False):
    out = d / sub
    out.mkdir(exist_ok=True)
    rows, log = [], []
    for p in sorted(d.glob(glob)):
        im = Image.open(p).convert("RGB")
        if chroma:
            a, layer, st = chroma_matte(im)
            layer.save(out / (p.stem + "__layer.png"))
            im = layer.convert("RGB")  # sheet shows the despilled pixels
        else:
            a, st = matte(im, t, key)
        a.save(out / p.name)
        st["image"] = str(p.relative_to(ROOT))
        log.append(st)
        print(json.dumps(st), flush=True)
        th = 300
        sm = im.resize((th, int(th * im.height / im.width)))
        am = a.resize(sm.size)
        row = [sm, Image.composite(sm, Image.new("RGB", sm.size, "black"), am), Image.composite(sm, checker(sm.size), am)]
        rows.append((p.stem, row))
    (out / "stats.jsonl").write_text("".join(json.dumps(s) + "\n" for s in log))
    if rows:
        tw, th = rows[0][1][0].size
        sheet = Image.new("RGB", (3 * (tw + 6), len(rows) * (th + 20)), "white")
        dr = ImageDraw.Draw(sheet)
        for i, (name, row) in enumerate(rows):
            dr.text((4, i * (th + 20) + 4), name, fill="black")
            for j, x in enumerate(row):
                sheet.paste(x, (j * (tw + 6), i * (th + 20) + 18))
        sheet.save(out / "sheet.png")
        print(f"[layers] sheet {out / 'sheet.png'}")


def main():
    ap = argparse.ArgumentParser()
    sp = ap.add_subparsers(dest="cmd", required=True)
    r = sp.add_parser("refs")
    r.add_argument("--target", default=str(P3))
    r.add_argument("--prefix", default="p3")
    m = sp.add_parser("matte")
    m.add_argument("dir")
    m.add_argument("--t", type=float, default=10.0)
    m.add_argument("--key", action="store_true", help="also drop enclosed flat near-key regions (grey key)")
    m.add_argument("--glob", default="*__s?.png")
    m.add_argument("--chroma", action="store_true", help="green chroma-key matte + despilled RGBA layer")
    m.add_argument("--sub", default="mattes")
    a = ap.parse_args()
    if a.cmd == "refs":
        refs(Path(a.target).resolve(), a.prefix)
    else:
        do_matte(Path(a.dir).resolve(), a.t, a.key, a.glob, a.sub, a.chroma)


if __name__ == "__main__":
    sys.exit(main())
