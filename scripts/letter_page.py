#!/usr/bin/env python
"""Letter a 2x2 page of 3:2 panels: in-art text (screens, whiteboards), stacked speech balloons and caption cards,
footer. Uses the comic repo compositor's assets: Comic Neue (framework/assets/fonts), brand ink/background
(framework/config/brand.json), the integrated-grid-v1 organic balloon outline (studio.mjs integratedPanel). Re-implemented
here because that template only takes square art and one <=12-word balloon per panel. No model is involved: all text is
drawn, so it is exact.

  letter_page.py production/007-lettering.yaml --out runs/007-lettered/page.png [--original comic.png]

Spec per panel (all geometry normalised to the panel):
  overlays:  - {type: screen, x, y, w, h, style: dark|light, title: str, lines: [str]}     # monospace, fills the box
             - {type: whiteboard, x, y, w, h, title: str, steps: [str], side: str}       # flowchart in ink
             - {type: label, x, y, w, h, text: "A/B/C", rot: deg}   # ink printed on a prop (mug), multiplied
             - {type: note, x, y, w, h, text: "A/B/C", rot: deg}    # sticky note: paper square + ink text
             every overlay also accepts avoid: false (balloon placement ignores it) and avoid_box: [x, y, w, h]
             (the box balloon placement avoids instead of x/y/w/h)
  balloons:  - {x, y, w, tx, ty, text, stack: bool, font_scale: float}            # manual placement
             - {speaker: panda|dragon, text, stack: bool, font_scale_max: float}  # automatic placement: the local
               judge locates the characters; the balloon may not cover any character or earlier balloon
             stack: each paragraph ("\n") becomes its own bubble, shrink-wrapped, chained downward with one merged
             outline; the tail leaves the last bubble. Otherwise one bubble holds all paragraphs.
  captions:  - {x, y, w, text, big}                                                          # torn-paper card
Words wrapped in *...* are bold + underlined.
"""
import argparse
import functools
import json
import math
import os
import random
import sys
from pathlib import Path

import yaml
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
FW = Path.home() / "Projects/asadani/tools/dev-panda-and-vibe-dragon/framework"
MONO = "/System/Library/Fonts/Menlo.ttc"
S = 2  # supersampling factor
JUDGE_MODEL = os.environ.get("JUDGE_MODEL", "mlx-community/Qwen3-VL-4B-Instruct-4bit")
FILL = (255, 253, 247)  # studio.mjs balloon fill #fffdf7


def hexrgb(h):
    return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))


@functools.lru_cache(maxsize=256)
def font(bold, px):
    return ImageFont.truetype(str(FW / f"assets/fonts/ComicNeue-{'Bold' if bold else 'Regular'}.ttf"), int(px))


def bez(p0, p1, p2, p3, n=28):
    return [tuple((1 - t) ** 3 * a + 3 * (1 - t) ** 2 * t * b + 3 * (1 - t) * t ** 2 * c + t ** 3 * d
                  for a, b, c, d in zip(p0, p1, p2, p3)) for t in (i / n for i in range(1, n + 1))]


def body_poly(bx, by, bw, bh):
    """studio.mjs integrated balloon outline (same control points), without its tail excursion."""
    pts = [(bx + bw * .5, by)]
    pts += bez(pts[-1], (bx + bw * .88, by - 4 * S), (bx + bw, by + bh * .08), (bx + bw, by + bh * .48))
    pts += bez(pts[-1], (bx + bw + 3 * S, by + bh * .84), (bx + bw * .86, by + bh), (bx + bw * .5, by + bh))
    pts += bez(pts[-1], (bx + bw * .1, by + bh + 2 * S), (bx, by + bh * .9), (bx, by + bh * .52))
    pts += bez(pts[-1], (bx - 2 * S, by + bh * .12), (bx + bw * .12, by), (bx + bw * .5, by))
    return pts


def tail_poly(box, tip):
    """Curved wedge: a wide base inside the bubble edge facing the tip, both sides bowing the same way, so it reads
    like a hand-drawn comic tail instead of a long needle."""
    bx, by, bw, bh = box
    cx, cy = bx + bw / 2, by + bh / 2
    tx, ty = tip
    if ty >= by + bh * 0.85:  # tip below: base on the bottom edge
        ex = min(max(tx, bx + bw * 0.28), bx + bw * 0.72)
        base = (ex, by + bh * 0.88)
        along = (1.0, 0.0)
    else:  # tip beside: base on the facing side
        ex = bx + bw * (0.92 if tx > cx else 0.08)
        base = (ex, min(max(ty, by + bh * 0.45), by + bh * 0.75))
        along = (0.0, 1.0)
    half = min(max(bw * 0.07, 22 * S), 46 * S)
    a = (base[0] - along[0] * half, base[1] - along[1] * half)
    b = (base[0] + along[0] * half, base[1] + along[1] * half)
    dx, dy = tx - base[0], ty - base[1]
    L = math.hypot(dx, dy) or 1
    nx, ny = -dy / L, dx / L  # normal; bow toward the bubble's centre side
    sgn = 1 if (nx * (cx - base[0]) + ny * (cy - base[1])) > 0 else -1
    bow = 0.16 * L * sgn

    def side(p, k):
        ctrl = ((p[0] + tx) / 2 + nx * bow * k, (p[1] + ty) / 2 + ny * bow * k)
        return [((1 - t) ** 2 * p[0] + 2 * (1 - t) * t * ctrl[0] + t * t * tx,
                 (1 - t) ** 2 * p[1] + 2 * (1 - t) * t * ctrl[1] + t * t * ty) for t in (i / 20 for i in range(21))]
    return side(a, 1.0) + side(b, 0.55)[::-1]


def tokens(par):
    out, emph = [], False
    for w in par.split(" "):
        if not w:
            continue
        s, e = w.startswith("*"), w.endswith("*")
        out.append((w.strip("*"), emph or s))
        emph = (emph or s) and not e
    return out


def layout(text, width, reg, bold):
    """Greedy wrap, then re-wrap narrower (same line count) while a paragraph ends on a single orphan word."""
    pars = _layout(text, width, reg, bold)
    out = []
    for k, lines in enumerate(pars):
        par = text.split("\n")[k]
        best, wd = lines, width
        while len(best) > 1 and len(best[-1]) == 1 and wd > width * 0.6:
            wd *= 0.95
            trial = _layout(par, wd, reg, bold)[0]
            if len(trial) > len(lines):
                break
            best = trial
        out.append(best)
    return out


def _layout(text, width, reg, bold):
    space = reg.getlength(" ")
    pars = []
    for par in text.split("\n"):
        lines, line, lw = [], [], 0.0
        for w, e in tokens(par):
            wl = (bold if e else reg).getlength(w)
            if line and lw + space + wl > width:
                lines.append(line)
                line, lw = [], 0.0
            lw += (space if line else 0) + wl
            line.append((w, e))
        lines.append(line)
        pars.append(lines)
    return pars


def line_w(line, reg, bold):
    return sum((bold if e else reg).getlength(w) for w, e in line) + reg.getlength(" ") * (len(line) - 1)


def text_height(pars, size):
    return sum(len(p) for p in pars) * size * 1.18 + (len(pars) - 1) * size * 0.55


def draw_text(d, pars, cx, top, size, reg, bold, ink):
    space = reg.getlength(" ")
    y = top
    for k, par in enumerate(pars):
        for line in par:
            widths = [(bold if e else reg).getlength(w) for w, e in line]
            x = cx - (sum(widths) + space * (len(line) - 1)) / 2
            for (w, e), wl in zip(line, widths):
                d.text((x, y), w, font=bold if e else reg, fill=ink)
                if e:
                    d.line((x, y + size * 1.05, x + wl, y + size * 1.05), fill=ink, width=3 * S)
                x += wl + space
            y += size * 1.18
        y += size * 0.55 if k < len(pars) - 1 else 0


def merged(d, polys, ink, lw):
    """Draw several polygons as one shape: thick ink along every edge, then fills on top, so only the outer edge of
    the union keeps its outline (stacked bubbles and tails join without inner lines)."""
    for p in polys:
        d.polygon(p, fill=ink)
        d.line(p + [p[0]], fill=ink, width=2 * lw, joint="curve")
    for p in polys:
        d.polygon(p, fill=FILL)


def char_boxes(art_path: Path, crop):
    """Character boxes from the local judge (scripts/judge.py locate), cached next to the art as <art>.locate.json,
    mapped from full-art fractions into the centre-cropped panel."""
    cache = art_path.with_suffix(".locate.json")
    if not cache.exists():
        sys.path.insert(0, str(ROOT / "scripts"))
        from judge import Judge
        res = Judge(JUDGE_MODEL).locate(art_path)
        if "chars" not in res:
            raise SystemExit(f"judge could not locate characters in {art_path.name}: {res}")
        cache.write_text(json.dumps({"model": JUDGE_MODEL, **res}, indent=2))
    res = json.loads(cache.read_text())
    x0, y0, cw, ch = crop
    fx = lambda v: min(max((v - x0) / cw, 0.0), 1.0)  # noqa: E731
    fy = lambda v: min(max((v - y0) / ch, 0.0), 1.0)  # noqa: E731
    out = []
    for c in res["chars"]:
        if not c.get("box"):
            continue
        conv = lambda b: [fx(b[0]), fy(b[1]), fx(b[2]), fy(b[3])] if b else None  # noqa: E731
        out.append({"label": c["label"], "box": conv(c["box"]), "head": conv(c.get("head"))})
    return out


def balloon_geom(b, ox, oy, pw, ph, size):
    """Bubble boxes (pixels) + wrapped text for one balloon spec at its x/y/w/font_scale."""
    fs = size * b.get("font_scale", 1.0)
    reg, bold = font(False, fs), font(True, fs)
    x0, y0, wmax = ox + b["x"] * pw, oy + b["y"] * ph, b["w"] * pw
    pad = fs * 0.9
    groups = b["text"].split("\n") if b.get("stack") else [b["text"]]
    boxes, texts, y = [], [], y0
    offsets = [0.0, 0.07, -0.05, 0.05]
    for i, t in enumerate(groups):
        pars = layout(t, wmax * 0.80 - pad, reg, bold)
        widest = max(line_w(l, reg, bold) for p in pars for l in p)
        bw = min(wmax, max((widest + pad) / 0.80, 3.2 * fs)) if (b.get("stack") or b.get("speaker")) else wmax
        bh = text_height(pars, fs) + 2.1 * fs
        cx = x0 + wmax / 2 + offsets[i % len(offsets)] * wmax * (1 if b.get("stack") else 0)
        bx = min(max(cx - bw / 2, x0 - 0.04 * pw), x0 + wmax - bw + 0.04 * pw)
        boxes.append((bx, y, bw, bh))
        texts.append(pars)
        y += bh - fs * 0.85  # overlap so the bubbles chain into one shape
    return boxes, texts, fs, reg, bold


def _overlap(a, b):
    """area of intersection of (x, y, w, h) a with (x1, y1, x2, y2) b"""
    ix = max(0, min(a[0] + a[2], b[2]) - max(a[0], b[0]))
    iy = max(0, min(a[1] + a[3], b[3]) - max(a[1], b[1]))
    return ix * iy


def tail_tip(lb, head, ox, oy, pw, ph, mode="auto"):
    """Tail tip just above the speaker's head (mode above), or beside it at eye level (mode side; also used when the
    bubble is level with the head)."""
    hx, hy = ox + (head[0] + head[2]) / 2 * pw, oy + head[1] * ph
    bot = lb[1] + lb[3]
    if bot < hy and mode != "side":
        x = min(max(lb[0] + lb[2] / 2, ox + (head[0] + 0.2 * (head[2] - head[0])) * pw),
                ox + (head[2] - 0.2 * (head[2] - head[0])) * pw)
        return x, oy + (head[1] - 0.01) * ph
    y = oy + (head[1] + 0.25 * (head[3] - head[1])) * ph
    return (ox + (head[0] - 0.01) * pw if lb[0] + lb[2] / 2 < hx else ox + (head[2] + 0.01) * pw), y


def auto_place(b, ox, oy, pw, ph, size, chars, avoid, taken, lane=(0.0, 1.0)):
    """Search x, y, width and font scale so the balloon covers no character (judge boxes, padded), no earlier balloon,
    as little of the in-art text props as possible, sits high and close above its speaker. Sets b[x, y, w, font_scale,
    tx, ty] in place and returns the cost (0 = clean)."""
    spk = next((c for c in chars if c["label"] == b["speaker"]), None)
    if spk is None:
        raise SystemExit(f"auto balloon: judge found no {b['speaker']} in this panel")
    head = spk.get("head") or spk["box"]
    m = 0.015
    body = [(ox + (c["box"][0] - m) * pw, oy + (c["box"][1] - m) * ph, ox + (c["box"][2] + m) * pw, oy + (c["box"][3] + m) * ph)
            for c in chars]
    heads = [(ox + (h[0] - m) * pw, oy + (h[1] - m) * ph, ox + (h[2] + m) * pw, oy + (h[3] + m) * ph)
             for h in (c.get("head") or c["box"] for c in chars)]
    props = [(ox + o["x"] * pw, oy + o["y"] * ph, ox + (o["x"] + o["w"]) * pw, oy + (o["y"] + o["h"]) * ph) for o in avoid]
    hx, hy = ox + (head[0] + head[2]) / 2 * pw, oy + head[1] * ph
    best = None
    for fsc in (1.0, 0.92, 0.84, 0.76):
        for w in [0.28 + 0.04 * k for k in range(12)]:
            for y in (0.02, 0.04, 0.07):
                for x in [0.01 + 0.02 * k for k in range(50)]:
                    if x + w > 0.99:
                        break
                    cand = dict(b, x=x, y=y, w=w, font_scale=fsc * b.get("font_scale_max", 1.0))
                    boxes, _, _, _, _ = balloon_geom(cand, ox, oy, pw, ph, size)
                    bot = boxes[-1][1] + boxes[-1][3]
                    if (bot - oy) / ph > 0.62 or boxes[-1][0] < ox or max(bx + bw for bx, _, bw, _ in boxes) > ox + pw:
                        continue
                    hit = sum(_overlap(bx, c) for bx in boxes for c in heads + taken)  # heads/balloons: no-go
                    soft = sum(_overlap(bx, c) for bx in boxes for c in body)  # loose body rectangles: avoid
                    prop = sum(_overlap(bx, c) for bx in boxes for c in props)
                    lb = boxes[-1]
                    inside = lambda q, r: r[0] <= q[0] <= r[2] and r[1] <= q[1] <= r[3]  # noqa: E731
                    others = [c for c, ch in zip(body, chars) if ch is not spk]
                    tails = []
                    for mode in ("above", "side"):  # whichever tail path is cleaner (e.g. side when a prop sits above the head)
                        tx, ty = tail_tip(lb, head, ox, oy, pw, ph, mode)
                        sx, sy = lb[0] + lb[2] / 2, lb[1] + lb[3] * 0.9
                        pts = [(sx + (tx - sx) * k / 20, sy + (ty - sy) * k / 20) for k in range(21)]
                        bad = sum(any(inside(q, r) for r in props + others) for q in pts) / len(pts)
                        ln = math.hypot(tx - sx, ty - sy) / pw
                        tails.append((2.0 * bad + 1.0 * ln, bad, ln, mode))
                    _, tail_bad, tail_len, tmode = min(tails)
                    cand["tail_mode"] = tmode
                    off = abs(lb[0] + lb[2] / 2 - hx) / pw  # sit above your own speaker (keeps tails from crossing)
                    lx0, lx1 = (min(bx for bx, _, _, _ in boxes) - ox) / pw, (max(bx + bw for bx, _, bw, _ in boxes) - ox) / pw
                    off += 3.0 * (max(0.0, lane[0] - lx0) + max(0.0, lx1 - lane[1]))  # soft lane: stray past the midpoint
                    cxn = (lb[0] + lb[2] / 2 - ox) / pw
                    off += 20.0 * (not (lane[0] <= cxn <= lane[1]))  # centre on the wrong side = crossed tails
                    cost = (1e3 * hit / (pw * ph) + 40 * soft / (pw * ph) + 5 * prop / (pw * ph) + 2.0 * tail_bad
                            + 1.0 * tail_len + 0.8 * off + 0.6 * (1 - fsc) + 0.2 * y)
                    if best is None or cost < best[0]:
                        best = (cost, cand, boxes)
        if best and best[0] < 1.5:  # a clean fit at this font size: stop shrinking
            break
    cost, cand, boxes = best
    b.update({k: cand[k] for k in ("x", "y", "w", "font_scale", "tail_mode")})
    tip_x, tip_y = tail_tip(boxes[-1], head, ox, oy, pw, ph, cand["tail_mode"])
    b["tx"], b["ty"] = (tip_x - ox) / pw, (tip_y - oy) / ph
    taken.extend((bx, by, bx + bw, by + bh) for bx, by, bw, bh in boxes)
    return cost


def balloon(d, b, ox, oy, pw, ph, size, ink):
    boxes, texts, fs, reg, bold = balloon_geom(b, ox, oy, pw, ph, size)
    bottom = boxes[-1][1] + boxes[-1][3]
    if (bottom - oy) / ph > 0.62:
        raise SystemExit(f"balloon '{b['text'][:30]}...' reaches {(bottom - oy) / ph:.2f} of the panel height; widen it")
    polys = [body_poly(*bx) for bx in boxes] + [tail_poly(boxes[-1], (ox + b["tx"] * pw, oy + b["ty"] * ph))]
    merged(d, polys, ink, 2 * S)
    for (bx, by, bw, bh), pars in zip(boxes, texts):
        draw_text(d, pars, bx + bw / 2, by + (bh - text_height(pars, fs)) / 2 - fs * 0.12, fs, reg, bold, ink)


def caption(d, c, ox, oy, pw, ph, size, ink):
    reg, bold = font(False, size), font(True, size)
    bx, by, bw = ox + c["x"] * pw, oy + c["y"] * ph, c["w"] * pw
    pad = size * 0.9
    pars = layout(c["text"], bw - 2 * pad, reg, bold)
    big = font(True, size * 1.9)
    bh = text_height(pars, size) + size * 0.6 + size * 1.9 * 1.2 + 2 * pad
    rnd = random.Random(7)
    edge = [(bx + bw * k / 40, by + rnd.uniform(-6, 6) * S) for k in range(41)]
    edge += [(bx + bw + rnd.uniform(-6, 6) * S, by + bh * k / 20) for k in range(1, 21)]
    edge += [(bx + bw - bw * k / 40, by + bh + rnd.uniform(-6, 6) * S) for k in range(1, 41)]
    edge += [(bx + rnd.uniform(-6, 6) * S, by + bh - bh * k / 20) for k in range(1, 20)]
    d.polygon(edge, fill=FILL, outline=ink, width=3 * S)
    top = by + pad
    draw_text(d, pars, bx + bw / 2, top, size, reg, bold, ink)
    y2 = top + text_height(pars, size) + size * 0.6
    wl = big.getlength(c["big"])
    d.text((bx + (bw - wl) / 2, y2), c["big"], font=big, fill=ink)
    d.line((bx + (bw - wl) / 2, y2 + size * 1.9 * 1.12, bx + (bw + wl) / 2, y2 + size * 1.9 * 1.12), fill=ink, width=5 * S)


def screen(page, o, ox, oy, pw, ph, ink):
    """Monospace text on a screen region. Drawn on its own layer, softened slightly, so it sits in pencil art."""
    x, y, w, h = ox + o["x"] * pw, oy + o["y"] * ph, o["w"] * pw, o["h"] * ph
    layer = Image.new("RGBA", page.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    dark = o.get("style", "dark") == "dark"
    bg, fg = ((38, 40, 38, 255), (222, 220, 212, 255)) if dark else ((236, 233, 224, 255), ink + (255,))
    d.rounded_rectangle((x, y, x + w, y + h), radius=6 * S, fill=bg)
    n = len(o["lines"]) + (2 if o.get("title") else 0)
    fs = min(h * 0.86 / max(n, 1) / 1.25, w * 0.9 / max(len(max(o["lines"] + [o.get("title", "")], key=len)), 1) / 0.62)
    mono = ImageFont.truetype(MONO, int(fs))
    ty = y + h * 0.07
    if o.get("title"):
        d.text((x + w * 0.05, ty), o["title"], font=ImageFont.truetype(MONO, int(fs * 1.15)), fill=fg)
        ty += fs * 1.15 * 1.25
        d.line((x + w * 0.05, ty, x + w * 0.95, ty), fill=fg, width=S)
        ty += fs * 0.6
    for line in o["lines"]:
        d.text((x + w * 0.05, ty), line, font=mono, fill=fg)
        ty += fs * 1.25
    page.alpha_composite(layer.filter(ImageFilter.GaussianBlur(0.6 * S)))


def _text_block(lines, w, h, bold=True, fill=(0, 0, 0, 255)):
    """RGBA tile w x h with the lines centred, the largest Comic Neue size that fits (90% of w, 85% of h)."""
    tile = Image.new("RGBA", (int(w), int(h)), (0, 0, 0, 0))
    d = ImageDraw.Draw(tile)
    fs = h * 0.85 / len(lines) / 1.15
    while fs > 4 and max(font(bold, fs).getlength(ln) for ln in lines) > w * 0.9:
        fs *= 0.95
    f = font(bold, fs)
    y = (h - len(lines) * fs * 1.15) / 2
    for ln in lines:
        d.text(((w - f.getlength(ln)) / 2, y), ln, font=f, fill=fill)
        y += fs * 1.15
    return tile


def _clip_composite(dst, tile, x, y):
    """alpha-composite tile onto dst at (x, y), clipped to dst (PIL refuses negative or overhanging offsets)."""
    x0, y0 = max(0, x), max(0, y)
    x1, y1 = min(dst.width, x + tile.width), min(dst.height, y + tile.height)
    if x1 > x0 and y1 > y0:
        dst.alpha_composite(tile.crop((x0 - x, y0 - y, x1 - x, y1 - y)), (x0, y0))


def in_panel(fn, page, o, ox, oy, pw, ph, ink):
    """Run an overlay drawer on a crop of its panel and paste it back, so nothing reaches the gutter or page edge."""
    panel = page.crop((ox, oy, ox + pw, oy + ph))
    fn(panel, o, 0, 0, pw, ph, ink)
    page.paste(panel, (ox, oy))


def prop_label(page, o, ox, oy, pw, ph, ink):
    """Words printed on a prop: ink, rotated, softened, multiplied onto the art (shading shows through)."""
    x, y, w, h = ox + o["x"] * pw, oy + o["y"] * ph, o["w"] * pw, o["h"] * ph
    tile = _text_block(o["text"].split("/"), w, h, fill=ink + (235,)).rotate(o.get("rot", 0), expand=True,
                                                                              resample=Image.BICUBIC)
    tile = tile.filter(ImageFilter.GaussianBlur(0.5 * S))
    from PIL import ImageChops
    bx, by = int(x + w / 2 - tile.width / 2), int(y + h / 2 - tile.height / 2)
    x0, y0 = max(0, bx), max(0, by)
    x1, y1 = min(page.width, bx + tile.width), min(page.height, by + tile.height)
    if x1 <= x0 or y1 <= y0:
        return
    tile = tile.crop((x0 - bx, y0 - by, x1 - bx, y1 - by))
    region = page.crop((x0, y0, x1, y1)).convert("RGB")
    inked = ImageChops.multiply(region, Image.new("RGB", region.size, ink))
    region.paste(inked, (0, 0), tile.split()[3])
    page.paste(region.convert("RGBA"), (x0, y0))


def sticky_note(page, o, ox, oy, pw, ph, ink):
    """A pale paper note with a soft shadow and ink text, rotated a few degrees."""
    x, y, w, h = ox + o["x"] * pw, oy + o["y"] * ph, o["w"] * pw, o["h"] * ph
    m = int(0.15 * w)
    tile = Image.new("RGBA", (int(w) + 2 * m, int(h) + 2 * m), (0, 0, 0, 0))
    d = ImageDraw.Draw(tile)
    d.rectangle((m + 3 * S, m + 4 * S, m + w + 3 * S, m + h + 4 * S), fill=(0, 0, 0, 90))
    tile = tile.filter(ImageFilter.GaussianBlur(3 * S))
    d = ImageDraw.Draw(tile)
    d.rectangle((m, m, m + w, m + h), fill=(238, 234, 222, 255), outline=ink + (255,), width=S)
    tile.alpha_composite(_text_block(o["text"].split("/"), w * 0.92, h * 0.8, fill=ink + (255,)),
                         (int(m + w * 0.04), int(m + h * 0.1)))
    tile = tile.rotate(o.get("rot", 0), expand=True, resample=Image.BICUBIC).filter(ImageFilter.GaussianBlur(0.4 * S))
    _clip_composite(page, tile, int(x + w / 2 - tile.width / 2), int(y + h / 2 - tile.height / 2))


def whiteboard(d, o, ox, oy, pw, ph, ink):
    """Flowchart in ink: title, a column of steps joined by arrows (last step unboxed, like the original's 'deploy'),
    and a side box with a dashed feedback loop (the 'iterate' arrow)."""
    x, y, w, h = ox + o["x"] * pw, oy + o["y"] * ph, o["w"] * pw, o["h"] * ph
    steps = o["steps"]
    d.text((x + w * 0.06, y + h * 0.04), o["title"], font=font(True, h * 0.085), fill=ink)
    col_w, top = w * 0.52, y + h * 0.18
    gap = (h * 0.78) / len(steps)
    bhgt = gap * 0.64
    sf = font(False, bhgt * 0.34)
    centers = []
    for i, s in enumerate(steps):
        by, bx = top + i * gap, x + w * 0.08
        if i < len(steps) - 1:
            d.rectangle((bx, by, bx + col_w, by + bhgt), outline=ink, width=2 * S)
        lines = s.split("|")
        lh = bhgt * 0.40
        ty = by + (bhgt - lh * len(lines)) / 2
        for ln in lines:
            d.text((bx + (col_w - sf.getlength(ln)) / 2, ty), ln, font=sf, fill=ink)
            ty += lh
        centers.append((bx + col_w / 2, by, by + bhgt))
        if i:
            px, _, pb = centers[i - 1]
            d.line((px, pb + 3 * S, px, by - 4 * S), fill=ink, width=2 * S)
            d.polygon([(px - 6 * S, by - 13 * S), (px + 6 * S, by - 13 * S), (px, by - 2 * S)], fill=ink)
    if o.get("side"):
        right = x + w * 0.08 + col_w
        lw = sf.getlength(o["side"])
        sx, sy = right + (x + w - right - lw - 16 * S) / 2, top + gap * 1.15
        d.rectangle((sx, sy, sx + lw + 16 * S, sy + bhgt * 0.8), outline=ink, width=2 * S)
        d.text((sx + 8 * S, sy + bhgt * 0.16), o["side"], font=sf, fill=ink)
        mid = sx + (lw + 16 * S) / 2
        y_top, y_bot = centers[0][1] + bhgt / 2, centers[-2][1] + bhgt / 2

        def dashed(a, b2):
            L = math.hypot(b2[0] - a[0], b2[1] - a[1])
            n = max(int(L / (9 * S)), 1)
            for k in range(0, n, 2):
                t0, t1 = k / n, min((k + 1) / n, 1)
                d.line((a[0] + (b2[0] - a[0]) * t0, a[1] + (b2[1] - a[1]) * t0,
                        a[0] + (b2[0] - a[0]) * t1, a[1] + (b2[1] - a[1]) * t1), fill=ink, width=2 * S)
        dashed((right, y_bot), (mid, y_bot))
        dashed((mid, y_bot), (mid, sy + bhgt * 0.8))
        dashed((mid, sy), (mid, y_top))
        dashed((mid, y_top), (right + 10 * S, y_top))
        d.polygon([(right + 1 * S, y_top), (right + 13 * S, y_top - 7 * S), (right + 13 * S, y_top + 7 * S)], fill=ink)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("spec")
    ap.add_argument("--out", required=True)
    ap.add_argument("--original", help="published page, for a side-by-side")
    a = ap.parse_args()
    spec = yaml.safe_load(Path(a.spec).read_text())
    brand = json.loads((FW / "config/brand.json").read_text())
    ink, paper = hexrgb(brand["ink"]), hexrgb(brand["background"])
    P = spec["page"]
    W, H, g, foot = P["width"] * S, P["height"] * S, P["gutter"] * S, P["footer"] * S
    size = spec["font_px"] * S
    page = Image.new("RGBA", (W, H), paper + (255,))
    pw, ph = (W - 3 * g) // 2, (H - 3 * g - foot) // 2
    placed = []
    for i, pan in enumerate(spec["panels"]):
        art = Image.open(ROOT / pan["art"]).convert("RGB")
        r = pw / ph  # centre-crop to the panel aspect, then scale
        aw, ah = art.size
        if aw / ah > r:
            cw = int(ah * r)
            art_crop = ((aw - cw) / 2 / aw, 0.0, cw / aw, 1.0)  # (x0, y0, w, h) as fractions of the art
            art = art.crop(((aw - cw) // 2, 0, (aw + cw) // 2, ah))
        else:
            ch = int(aw / r)
            art_crop = (0.0, (ah - ch) / 2 / ah, 1.0, ch / ah)
            art = art.crop((0, (ah - ch) // 2, aw, (ah + ch) // 2))
        ox, oy = g + (i % 2) * (pw + g), g + (i // 2) * (ph + g)
        page.paste(art.resize((pw, ph), Image.LANCZOS), (ox, oy))
        for o in pan.get("overlays", []):
            if o["type"] == "screen":
                screen(page, o, ox, oy, pw, ph, ink)
            elif o["type"] == "whiteboard":
                whiteboard(ImageDraw.Draw(page), o, ox, oy, pw, ph, ink)
            elif o["type"] == "label":
                in_panel(prop_label, page, o, ox, oy, pw, ph, ink)
            elif o["type"] == "note":
                in_panel(sticky_note, page, o, ox, oy, pw, ph, ink)
            else:
                raise SystemExit(f"unknown overlay type {o['type']}")
        d = ImageDraw.Draw(page)
        chars = None
        taken = [(ox + c["x"] * pw, oy + c["y"] * ph, ox + (c["x"] + c["w"]) * pw, oy + (c["y"] + 0.35) * ph)
                 for c in pan.get("captions", [])]
        order = sorted(pan.get("balloons", []), key=lambda x: -len(x["text"]))  # longest speech claims space first
        for b in order:
            if b.get("speaker"):  # automatic placement from the local judge's character boxes
                if chars is None:
                    chars = char_boxes(ROOT / pan["art"], art_crop)
                spk = sorted({x["speaker"] for x in pan["balloons"] if x.get("speaker")},
                             key=lambda c: next(((h["head"] or h["box"])[0] for h in chars if h["label"] == c), 0.5))
                lane = (0.0, 1.0)
                if len(spk) == 2:  # two speakers: each balloon keeps to its speaker's side (reading order, no crossing)
                    hc = {h["label"]: ((h["head"] or h["box"])[0] + (h["head"] or h["box"])[2]) / 2 for h in chars}
                    mid = (hc.get(spk[0], 0.3) + hc.get(spk[1], 0.7)) / 2
                    lane = (0.0, mid) if b["speaker"] == spk[0] else (mid, 1.0)
                avoid = [dict(zip("xywh", o["avoid_box"])) if o.get("avoid_box") else o
                         for o in pan.get("overlays", []) if o.get("avoid", True)]
                cost = auto_place(b, ox, oy, pw, ph, size, chars, avoid, taken, lane)
                placed.append({"panel": i + 1, "speaker": b["speaker"], "cost": round(cost, 3),
                               **{k: round(b[k], 3) for k in ("x", "y", "w", "font_scale", "tx", "ty")},
                               "tail": b["tail_mode"]})
        for b in pan.get("balloons", []):
            balloon(d, b, ox, oy, pw, ph, size, ink)
        for c in pan.get("captions", []):
            caption(d, c, ox, oy, pw, ph, size, ink)
        d.rectangle((ox, oy, ox + pw - 1, oy + ph - 1), outline=ink, width=5 * S)
    d = ImageDraw.Draw(page)
    fy = H - foot
    d.line((g, fy + 8 * S, W - g, fy + 8 * S), fill=ink, width=2 * S)
    ff = font(True, 40 * S)
    d.text((g + 8 * S, fy + 22 * S), spec["footer_left"], font=ff, fill=ink)
    d.text((W - g - 8 * S - ff.getlength(spec["footer_right"]), fy + 22 * S), spec["footer_right"], font=ff, fill=ink)
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    page = page.convert("RGB").resize((W // S, H // S), Image.LANCZOS)
    page.save(out)
    page.resize((390, int(390 * page.height / page.width)), Image.LANCZOS).save(out.with_name(out.stem + "-preview-390.png"))
    if a.original:
        o = Image.open(a.original).convert("RGB").resize(page.size, Image.LANCZOS)
        both = Image.new("RGB", (page.width * 2 + 40, page.height), "white")
        both.paste(o, (0, 0))
        both.paste(page, (page.width + 40, 0))
        both.save(out.with_name(out.stem + "-vs-original.png"))
    if placed:
        out.with_name(out.stem + "-placement.json").write_text(json.dumps(placed, indent=2))
        for p in placed:
            print(f"auto balloon: {p}")
    print(out)


if __name__ == "__main__":
    main()
