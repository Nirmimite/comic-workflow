#!/usr/bin/env python
"""Layered panels Phase 1 (notes/plan-layered-panels.md + Codex revision): is a layered P3 as coherent as a generated one?

Steps (one model in memory at a time; queue: scripts/queue_layers_phase1.sh):
  flux3    --out D   FLUX 3 plates (P3 scene, no characters, 2 seeds) + 2 control regenerations of P3 (its own prompt and
                     refs, seeds 2/3; outpaint + tone happen in the queue like the real P3)
  plates4b --out D   4B + A5 plates (short3-style prompt, P3 background crop as reference, 2 seeds)
  compose  --out D   judge (LOOP_JUDGE) head boxes on P3 and on the two Phase-0 layers; head-matched placement, explicit
                     z (panda over dragon), plates and layers tone-matched to P3; writes D/compose/*.png + layers.json
  harmonize --out D  4B editor seam pass per composite, restored to (band) alpha-edge band or (wide) layer bbox + 0.05;
                     exactness check outside the mask
  sheet    --out D   blind, shuffled sheet of every composite + controls; key in D/blind-key.json (do not look while labelling)
Pre-registered inputs: Phase-0 green layers s1 (panda and dragon), no picking.
"""
import argparse
import gc
import json
import random
import sys
import time
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, str(Path(__file__).resolve().parent))
from gen_batch import load, peak_gb, reset_peak  # noqa: E402
from judge import LOOP_JUDGE  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
P3 = ROOT / "runs/007-finish-v3/tone/007-p3-duo-new-paradigm__s1__op-s1__op-s1__tone.png"
P3_META = json.loads((ROOT / "runs/20261214-102458-007-lgtm-redo/out/007-p3-duo-new-paradigm__s1.json").read_text())
LAYER_DIR = ROOT / "runs/20261215-131943-phase0-green/out/mattes"
LAYERS = {"panda": LAYER_DIR / "l0-panda-green__s1__layer.png", "dragon": LAYER_DIR / "l0-dragon-green__s1__layer.png"}
Z = {"dragon": 1, "panda": 2}  # explicit (plan revision 1): panda's laptop is in front
LORA = ROOT / "train/loras/A5-step0001320.safetensors"
W, H = 1152, 768
STYLE = ("Style: Detailed graphite pencil shading with confident black ink contours on warm ivory paper texture. "
         "Monochrome greys only. Same rendering, line weight and paper tone as the attached reference.")
SCENE = ("Medium wide shot of an empty office corner: a blank whiteboard on the wall in the lower middle, misty city "
         "skyline at the lower left and lower right, the dark edge of a desk along the very bottom, a large calm empty "
         "wall area in the upper half. No characters, no people, no animals, no chairs. No text, no speech bubbles.")
SEEDS = (1, 2)


def log(rec, out):
    rec["t"] = time.strftime("%H:%M:%S")
    with open(out / "phase1.jsonl", "a") as f:
        f.write(json.dumps(rec) + "\n")
    print("[phase1] " + json.dumps(rec), flush=True)


def bg_ref(out):
    p = out / "p3-background-ref.png"
    if not p.exists():
        Image.open(P3).convert("RGB").crop((0, 0, W, int(0.42 * H))).save(p)  # wall + skyline tops, no character
    return p


def free():
    gc.collect()
    import mlx.core as mx
    (getattr(mx, "clear_cache", None) or mx.metal.clear_cache)()


def gen(model, prompt, refs, seed, path, meta, out, steps):
    reset_peak()
    t = time.time()
    r = model.generate_image(seed=seed, prompt=prompt, image_paths=[str(x) for x in refs], width=W, height=H,
                             num_inference_steps=steps)
    r.image.save(path)
    log({"event": "gen", "image": str(path.relative_to(ROOT)), "seed": seed, "steps": steps, "refs": [str(x) for x in refs],
         "prompt": prompt, "image_s": round(time.time() - t, 2), "mlx_peak_gb": round(peak_gb(), 2), **meta}, out)


def cmd_flux3(out):
    m = load("flux3", 8, None)
    (out / "plates").mkdir(exist_ok=True)
    (out / "controls").mkdir(exist_ok=True)
    for s in SEEDS:
        gen(m, SCENE + " " + STYLE, [bg_ref(out)], s, out / "plates" / f"plate-flux3__s{s}.png",
            {"model": "flux3", "q": 8, "kind": "plate"}, out, 16)
    refs = [ROOT / "data/refs" / f"{x}.png" for x in P3_META["refs"]]
    for s in (2, 3):  # P3 itself is seed 1 of this exact call
        gen(m, P3_META["prompt"], refs, s, out / "controls" / f"007-p3-duo-new-paradigm__s{s}.png",
            {"model": "flux3", "q": 8, "kind": "control"}, out, P3_META["steps"])


def cmd_plates4b(out):
    m = load("flux2-4b", 8, str(LORA))
    (out / "plates").mkdir(exist_ok=True)
    prompt = "dpvdstyle, " + SCENE.rstrip(".") + ", no logos"
    for s in SEEDS:
        gen(m, prompt, [bg_ref(out)], s, out / "plates" / f"plate-4b__s{s}.png",
            {"model": "flux2-4b", "q": 8, "lora": str(LORA.relative_to(ROOT)), "kind": "plate"}, out, 4)


def place_layer(L: Image.Image, x0: int, y0: int):
    """Full-canvas RGBA with L at (x0, y0), alpha copied once (Codex: paste(L, pos, L) squared the edge alpha)."""
    full = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    cx0, cy0 = max(0, -x0), max(0, -y0)
    crop = L.crop((cx0, cy0, min(L.width, W - x0), min(L.height, H - y0)))
    full.paste(crop, (x0 + cx0, y0 + cy0))  # no mask: RGBA copied as is
    return full


def tone_layer(full: Image.Image, under: Image.Image, p3im: Image.Image, box):
    """Gamma for a full-canvas RGBA layer: chosen on (layer over what is beneath it) cropped to the P3 character box vs
    the same P3 crop, so transparent pixels don't skew the histogram; applied to the layer's RGB only."""
    from iterate import tone_to
    from tone_match import curve
    bx = tuple(int(v * s) for v, s in zip(box, (W, H, W, H)))
    trial = under.convert("RGBA")
    trial.alpha_composite(full)
    _, info = tone_to(trial.convert("RGB").crop(bx), p3im.crop(bx))
    rgb = curve(full.convert("RGB"), info["gamma"]) if abs(info["gamma"] - 1.0) > 1e-6 else full.convert("RGB")
    out = rgb.convert("RGBA")
    out.putalpha(full.getchannel("A"))
    return out, info


def cmd_compose(out):
    from judge import Judge
    J = Judge(LOOP_JUDGE)
    (out / "compose").mkdir(exist_ok=True)
    p3 = J.locate(P3)
    log({"event": "locate", "image": str(P3.relative_to(ROOT)), "judge": LOOP_JUDGE, **p3}, out)
    tgt = {c["label"]: c for c in p3["chars"]}
    p3im = Image.open(P3).convert("RGB")
    place = {}
    for who, lp in LAYERS.items():
        L = Image.open(lp).convert("RGBA")
        flat = Image.new("RGB", L.size, (150, 150, 150))
        flat.paste(L, (0, 0), L)
        fp = out / "compose" / f"layer-{who}-on-grey.png"
        flat.save(fp)
        loc = J.locate(fp)
        log({"event": "locate", "image": str(fp.relative_to(ROOT)), "judge": LOOP_JUDGE, **loc}, out)
        lh = next(c for c in loc["chars"] if c["label"] == who)["head"]
        th = tgt[who]["head"]
        lw, lh_px = L.size
        sc = ((th[3] - th[1]) * H) / ((lh[3] - lh[1]) * lh_px)  # head height in P3 px / head height in layer px
        cx_t, cy_t = (th[0] + th[2]) / 2 * W, (th[1] + th[3]) / 2 * H
        cx_l, cy_l = (lh[0] + lh[2]) / 2 * lw * sc, (lh[1] + lh[3]) / 2 * lh_px * sc
        place[who] = {"scale": round(sc, 4), "x": int(round(cx_t - cx_l)), "y": int(round(cy_t - cy_l)), "z": Z[who],
                      "anchor_bottom_centre": [int(round(cx_t - cx_l + lw * sc / 2)), int(round(cy_t - cy_l + lh_px * sc))],
                      "layer": str(lp.relative_to(ROOT)), "p3_head": th, "layer_head": lh, "props": ["chair", "laptop"] if who == "panda" else ["chair"]}
    del J
    free()
    from judge import Judge
    J = Judge(LOOP_JUDGE)
    props = sorted({x for P in place.values() for x in P["props"]} | {"person", "panda", "dragon"})
    plate_props = {}
    for pp in sorted((out / "plates").glob("plate-*.png")):  # plan revision 2: layer props must not also be in the plate
        plate_props[pp.name] = {o: J.count(pp, o) for o in props}
        log({"event": "plate_props", "image": str(pp.relative_to(ROOT)), "judge": LOOP_JUDGE, "counts": plate_props[pp.name],
             "dup": [o for o, n in plate_props[pp.name].items() if n]}, out)
    del J
    free()
    for pp in sorted((out / "plates").glob("plate-*.png")):
        plate, pinfo = __import__("iterate").tone_to(Image.open(pp).convert("RGB"), p3im)
        canvas = plate.convert("RGBA")
        manifest = {"plate": str(pp.relative_to(ROOT)), "plate_tone": pinfo, "plate_props": plate_props[pp.name],
                    "plate_dup_props": [o for o, n in plate_props[pp.name].items() if n], "layers": []}
        for who in sorted(place, key=lambda w: place[w]["z"]):
            P = place[who]
            L = Image.open(LAYERS[who]).convert("RGBA")
            L = L.resize((int(L.width * P["scale"]), int(L.height * P["scale"])), Image.LANCZOS)
            x0, y0 = P["x"], P["y"]
            full = place_layer(L, x0, y0)
            # v1 used tone_layer (gamma on the P3 character box): pinned at the 1.8 limit for every layer -> near-black
            # characters (the box crop is dominated by P3's darker wall). Layers come from the same 4B+A5 style: no tone.
            linfo = {"gamma": 1.0, "note": "layer tone off (v1 gamma pinned at 1.8, archived in v1-gamma-bug/)"}
            lpath = out / "compose" / f"{pp.stem}__{who}-rgba.png"
            full.save(lpath)
            canvas = Image.alpha_composite(canvas, full)
            manifest["layers"].append({"id": who, "rgba": str(lpath.relative_to(ROOT)), "tone": linfo, **P})
        cp = out / "compose" / f"{pp.stem}__none.png"
        canvas.convert("RGB").save(cp)
        (out / "compose" / f"{pp.stem}__layers.json").write_text(json.dumps(manifest, indent=2))
        log({"event": "compose", "image": str(cp.relative_to(ROOT)), "manifest": manifest}, out)


HARM = ("Clean up this pencil comic panel so it reads as one drawing: blend the edges where the characters meet the "
        "background, add soft graphite contact shadows under them, match the paper grain. Keep both characters, their "
        "size, position, pose and face exactly unchanged. Same monochrome graphite pencil and ink style. No text, no "
        "speech bubbles.")


def masks(manifest, kind, root=ROOT, size=(W, H)):
    import cv2
    W, H = size
    m = np.zeros((H, W), np.uint8)
    for L in manifest["layers"]:
        a = np.asarray(Image.open(root / L["rgba"]).getchannel("A"))
        fg = (a > 127).astype(np.uint8) * 255
        if kind == "band":
            k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (49, 49))  # 24 px each side of the alpha edge
            m |= cv2.dilate(fg, k) & ~cv2.erode(fg, k)
            # Codex: contact shadows fall OUTSIDE the edge band, below/behind the figure -> also allow a strip under it
            down = cv2.dilate(fg, np.ones((int(0.06 * H), 1), np.uint8), anchor=(0, int(0.06 * H) - 1))  # anchor at the kernel bottom: grows DOWN
            m |= cv2.dilate(down, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (25, 25))) & ~cv2.erode(fg, k)
        else:
            ys, xs = np.nonzero(a > 127)
            mx_, my_ = int(0.05 * W), int(0.05 * H)  # plan: bbox + 0.05 per axis (Codex: was 0.05*W on both)
            m[max(0, ys.min() - my_):ys.max() + my_ + int(0.06 * H), max(0, xs.min() - mx_):xs.max() + mx_] = 255
    hard = m.copy()
    soft = np.asarray(Image.fromarray(m).filter(ImageFilter.GaussianBlur(8))).astype(np.float32) / 255
    return hard, soft


def cmd_harmonize(out):
    from iterate import tone_to
    model = load("flux2-4b", 8, str(LORA))
    for mp in sorted((out / "compose").glob("*__layers.json")):
        man = json.loads(mp.read_text())
        base = mp.with_name(mp.name.replace("__layers.json", "__none.png"))
        src = Image.open(base).convert("RGB")
        reset_peak()
        t = time.time()
        r = model.generate_image(seed=1, prompt=HARM, image_paths=[str(base)], width=W, height=H, num_inference_steps=4)
        ed, tinfo = tone_to(r.image.convert("RGB"), src)
        dt = round(time.time() - t, 2)
        ed.save(base.with_name(base.stem.replace("__none", "__raw-edit") + ".png"))
        for kind in ("band", "wide"):
            hard, soft = masks(man, kind)
            a = np.asarray(src).astype(np.float32)
            b = np.asarray(ed).astype(np.float32)
            res = (a * (1 - soft[..., None]) + b * soft[..., None]).round().astype(np.uint8)
            outp = base.with_name(base.stem.replace("__none", f"__{kind}") + ".png")
            Image.fromarray(res).save(outp)
            outside = soft < 1e-6  # exactness: outside the feathered mask nothing may change
            md = int(np.abs(res.astype(int) - np.asarray(src).astype(int))[outside].max()) if outside.any() else 0
            log({"event": "harmonize", "image": str(outp.relative_to(ROOT)), "kind": kind, "seed": 1, "prompt": HARM,
                 "tone": tinfo, "edit_s": dt, "mlx_peak_gb": round(peak_gb(), 2), "mask_frac": round(float((hard > 0).mean()), 4),
                 "max_abs_diff_outside_mask": md}, out)


def cmd_sheet(out):
    items = sorted(str(p.relative_to(ROOT)) for k in ("none", "band", "wide") for p in (out / "compose").glob(f"*__{k}.png"))
    items += [str(P3.relative_to(ROOT))] + sorted(str(p.relative_to(ROOT)) for p in (out / "controls").glob("*__tone.png"))
    rng = random.Random(20261215)
    rng.shuffle(items)
    key = {f"#{i + 1}": p for i, p in enumerate(items)}
    (out / "blind-key.json").write_text(json.dumps(key, indent=2))
    bd = out / "blind"
    bd.mkdir(exist_ok=True)
    for k, p in key.items():
        Image.open(ROOT / p).convert("RGB").save(bd / f"{k[1:].zfill(2)}.png")
    tw, th = 576, 384
    cols = 3
    rows = (len(items) + cols - 1) // cols
    sh = Image.new("RGB", (cols * (tw + 8), rows * (th + 26)), "white")
    d = ImageDraw.Draw(sh)
    for i, (k, p) in enumerate(key.items()):
        im = Image.open(ROOT / p).convert("RGB").resize((tw, th))
        x, y = (i % cols) * (tw + 8), (i // cols) * (th + 26)
        sh.paste(im, (x, y + 22))
        d.text((x + 4, y + 4), k, fill="black")
    sh.save(out / "blind-sheet.png")
    print(f"[phase1] blind sheet {out / 'blind-sheet.png'} ({len(items)} images)")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["flux3", "plates4b", "compose", "harmonize", "sheet"])
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    out = Path(a.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    print(f"[phase1] judge model: {LOOP_JUDGE}; layers: {LAYERS}", flush=True)
    globals()["cmd_" + a.cmd](out)


if __name__ == "__main__":
    main()
