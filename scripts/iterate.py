#!/usr/bin/env python
"""Iterative panel refinement with two local models: the generator/editor (FLUX.2 klein 4B + A5 LoRA, edit mode) and
the judge (scripts/judge.py, a small vision-language model). Nothing leaves the laptop.

  iterate.py --start PANEL.png --instruct "make the panda a little smaller" [--instruct ...] \
             --chars panda [--chars dragon] [--candidates 3] [--rounds 3] --out runs/<dir>
  (run it through run.py for telemetry)

Each human instruction becomes a step with an ACTION and a CHECK:
  smaller / bigger <char>        single: shrink+outpaint / zoom edit          check: judge box area ratio
                                 two-shot: cut-out, rescale, paste, blend     (relative to the other character)
  move <char> (to the) left|right single: shrink+outpaint anchored that side   check: box centre shift
                                 two-shot: cut-out, shift, paste, blend       (relative to the other character)
  <char> face|look|turn left|right FLUX 3 re-draw with the judge's boxes as    check: judge yes/no question
                                 layout + a direction-matched pose ref (mirrored if needed) + judge scene text
  anything else                  action: instruction edit                     check: judge yes/no "does it satisfy"
Every candidate is also guarded: no new anatomy/canon flags vs the start (judge checklist) and character identity
(DINOv2 margin vs the reference crops, eval/score.py) must not drop by more than 0.05.
Per round: K candidates (seeds) -> judge -> pass = check ok + guards ok -> best pass wins and becomes the new start;
no pass -> next round with new seeds (and a firmer phrasing for edits). Steps run in order.
Logs: <out>/loop.jsonl (every candidate, judge answers, timings), <out>/round-<r>-step-<s>.png contact sheets,
<out>/final.png.
"""
import argparse
import json
import re
import sys
import time
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "eval"))
LORA = ROOT / "train/loras/A5-step0001320.safetensors"
POSE_REFS = {("panda", "left"): "panda-002-r2-listening-profile", ("panda", "right"): "panda-002-r2-listening-profile",
             ("dragon", "left"): "dragon-004-p2-sipping-profile", ("dragon", "right"): "dragon-004-p2-sipping-profile"}
NAME = {"panda": "Dev Panda (the panda)", "dragon": "Vibe Dragon (the dragon)"}
ANATOMY = ("characters", "extra character", "panda ears", "panda eye patches", "spectacles", "no hoodie",
           "dragon tails", "dragon human-like hands", "dragon wings", "dragon clothing", "hybrid", "extra/missing limbs",
           "limb on wrong", "missing hand")


def parse(instr: str, chars: list[str]) -> dict:
    t = instr.lower()
    who = next((c for c in ("panda", "dragon") if c in t), chars[0] if len(chars) == 1 else None)
    side = "left" if re.search(r"\bleft\b", t) else "right" if re.search(r"\bright\b", t) else None
    if who and re.search(r"\b(smaller|shrink|less big)\b", t):
        return {"kind": "scale", "who": who, "factor": 0.85 if "little" in t or "bit" in t else 0.75}
    if who and re.search(r"\b(bigger|larger|enlarge|closer)\b", t):
        return {"kind": "zoom", "who": who, "factor": 1.15 if "little" in t or "bit" in t else 1.3}
    if who and side and re.search(r"\bmove\b", t):
        return {"kind": "move", "who": who, "side": side}
    if who and side and re.search(r"\b(face|facing|look|looking|turn)\b", t):
        return {"kind": "face", "who": who, "side": side}
    return {"kind": "edit", "who": who}


class Tools:
    def __init__(self, judge_model):
        from judge import Judge
        self.judge = Judge(judge_model)
        self.gen = None
        self.tone_log = {}
        self.pose_cache = {}
        self.seam_region = {}
        self.obj_box = {}
        self.target_box = {}  # candidate -> box of the object a "remove" instruction targets

    def generator(self, kind="edit4b"):
        """One image model in memory at a time: 'edit4b' (FLUX.2 klein 4B + A5, edit) or 'flux3' (FLUX 3 Klein)."""
        if getattr(self, "gen_kind", None) != kind:
            import gc
            import mlx.core as mx
            from gen_batch import load
            self.gen = None
            gc.collect()
            (getattr(mx, "clear_cache", None) or mx.metal.clear_cache)()
            self.gen = load("flux2-4b", 8, str(LORA)) if kind == "edit4b" else load("flux3", 8, None)
            self.gen_kind = kind
        return self.gen

    def edit(self, src: Path, prompt: str, seed: int, out: Path, refs=(), tone_ref: Path | None = None):
        """Editor call. The 4B editor lightens graphite (trial 2c), so the result is tone-matched back to `tone_ref`
        (default: the edit's own input) with tone_match's paper-safe gamma curve; logged in self.tone_log."""
        img = Image.open(src)
        t = time.time()
        r = self.generator("edit4b").generate_image(seed=seed, prompt=prompt, image_paths=[str(src), *refs],
                                                    width=img.width, height=img.height, num_inference_steps=4)
        fixed, info = tone_to(r.image.convert("RGB"), Image.open(tone_ref or src).convert("RGB"))
        fixed.save(out)
        self.tone_log[str(out)] = info
        return round(time.time() - t, 2)

    def composite(self, src: Path, who: str, boxes: dict, scale: float, dx: float, seed: int, out: Path):
        """Per-character resize/move in a two-shot: cut the character's box, fill the hole with paper, paste it
        rescaled (bottom-centre anchored) and shifted by dx (fraction of width), then let the editor blend seams over
        the whole panel. (Tried 2026-12-14: a GrabCut-silhouette paste + Telea-inpainted hole + close-up blend made
        it worse: duplicated laptop, smeared/extended whiteboard frame. Kept this version; see journal.)"""
        from PIL import ImageFilter
        im = Image.open(src).convert("RGB")
        W, H = im.size
        b = boxes[who]["box"]
        m = 0.015
        x0, y0, x1, y1 = (max(0, int((b[0] - m) * W)), max(0, int((b[1] - m) * H)),
                          min(W, int((b[2] + m) * W)), min(H, int((b[3] + m) * H)))
        cut = im.crop((x0, y0, x1, y1))
        ring = im.crop((max(0, x0 - 30), max(0, y0 - 30), min(W, x1 + 30), y0)).resize((1, 1), Image.BOX)
        fill = ring.getpixel((0, 0)) if y0 > 0 else (226, 222, 212)
        canvas = im.copy()
        hole = Image.new("RGB", (x1 - x0, y1 - y0), fill)
        for o, ob in boxes.items():  # keep the other character's pixels inside the hole
            if o == who:
                continue
            ob = ob["box"]
            ox0, oy0, ox1, oy1 = int(ob[0] * W), int(ob[1] * H), int(ob[2] * W), int(ob[3] * H)
            ix0, iy0, ix1, iy1 = max(x0, ox0), max(y0, oy0), min(x1, ox1), min(y1, oy1)
            if ix1 > ix0 and iy1 > iy0:
                hole.paste(im.crop((ix0, iy0, ix1, iy1)), (ix0 - x0, iy0 - y0))
        canvas.paste(hole.filter(ImageFilter.GaussianBlur(2)), (x0, y0))
        nw, nh = int(cut.width * scale), int(cut.height * scale)
        cut = cut.resize((nw, nh), Image.LANCZOS)
        cx = (x0 + x1) / 2 + dx * W
        px, py = int(cx - nw / 2), y1 - nh  # bottom-centre anchored (characters stay on the floor/desk line)
        f = max(6, int(min(nw, nh) * 0.06))  # feathered edges: no straight cut line for the editor to keep
        mask = Image.new("L", (nw, nh), 0)
        ImageDraw.Draw(mask).rectangle((f, f, nw - 1 - f, nh - 1), fill=255)  # bottom edge stays hard (floor line)
        mask = mask.filter(ImageFilter.GaussianBlur(f / 2))
        canvas.paste(cut, (px, py), mask)
        pp = out.with_name(out.stem + "__comp.png")
        canvas.save(pp)
        mg = 0.05  # region the seam guard zooms into: old box + new box + margin
        self.seam_region[str(out)] = (max(0, min(x0, px) / W - mg), max(0, min(y0, py) / H - mg),
                                      min(1, max(x1, px + nw) / W + mg), min(1, max(y1, py + nh) / H + mg))
        return self.edit(pp, "Clean up this pencil comic panel: blend any visible seams, flat blank patches and cut "
                             "edges into the surrounding background (wall, window, skyline, desk) so it looks like one "
                             "seamless drawing. Keep both characters, their size, position, pose and face exactly "
                             "unchanged. Same monochrome graphite pencil and ink style. No text, no speech bubbles.",
                         seed, out, tone_ref=src)

    def redraw(self, src: Path, chars, boxes: dict, who: str, side: str, seed: int, out: Path, rnd: int):
        """FLUX 3 re-draw: same layout (judge boxes -> FLUX 3 bbox), scene from the judge, target character turned."""
        import yaml
        from gen_batch import build_prompt
        cov = yaml.safe_load((ROOT / "data/coverage.yaml").read_text())
        if not hasattr(self, "scene"):
            self.scene = {}
        if str(src) not in self.scene:
            txt, _ = self.judge.ask(src, "Describe this comic panel in two sentences for an illustrator: who is in it, "
                                         "where each one is (left/right), their pose, expression and what they hold, "
                                         "and the background. Do not mention the drawing style.", max_tokens=160)
            self.scene[str(src)] = txt.strip()
        scene = self.scene[str(src)]
        firm = "" if rnd == 1 else f" Clear {side}-facing profile: snout or face, eyes and chest point to the {side}."
        turn = (f"{NAME[who]} is turned to face the {side} side of the picture (the viewer's {side}).{firm} "
                "Everything else as described.")
        bbox = []
        for c in chars:
            b = boxes.get(c, {}).get("box")
            if b:
                d = (f"{NAME[c]}, facing {side}" if c == who else NAME[c])
                bbox.append({"id": c, "bbox": [int(b[1] * 1000), int(b[0] * 1000), int(b[3] * 1000), int(b[2] * 1000)],
                             "desc": d})
        sc = {"char": "duo" if len(chars) > 1 else chars[0], "text": f"{scene} {turn}", "bbox": bbox}
        prompt = build_prompt(sc, cov["canon"], use_bbox=len(chars) > 1)
        refs = [self.facing_ref(who, side)] + [str(ROOT / "data/refs" / f"{x}.png") for c in chars if c != who
                                               for x in cov["refs"][c][:1]]
        img = Image.open(src)
        t = time.time()
        r = self.generator("flux3").generate_image(seed=seed, prompt=prompt, image_paths=refs, width=img.width,
                                                   height=img.height, num_inference_steps=16)
        r.image.save(out)
        out.with_suffix(".prompt.txt").write_text(prompt)
        return round(time.time() - t, 2)

    def remove_paste(self, src: Path, who: str, boxes: dict, scale: float, dx: float, seed: int, out: Path,
                     matte: bool = False):
        """Two-shot move/resize, plan-loop-fixes-2.md 1a (agreed with Codex 2026-12-15): (1) a removal edit draws a
        coherent background where the character was (removal is our most reliable edit), restored to the old box;
        (2) the original character cut is pasted, feathered, at the new place on that plate; (3) a seam-blend edit is
        restored to a band around the pasted rectangle only. The flat hole the old method gave the editor to invent
        frame stubs / laptops in is gone, and the blend cannot touch the rest of the panel."""
        from PIL import ImageFilter
        im = Image.open(src).convert("RGB")
        W, H = im.size
        b = boxes[who]["box"]
        m = 0.015
        x0, y0, x1, y1 = (max(0, int((b[0] - m) * W)), max(0, int((b[1] - m) * H)),
                          min(W, int((b[2] + m) * W)), min(H, int((b[3] + m) * H)))
        cut = im.crop((x0, y0, x1, y1))
        plate = out.with_name(out.stem + "__plate.png")
        t = time.time()
        others = [o for o in boxes if o != who]
        keep = (f" Keep {' and '.join(NAME[o] for o in others)} exactly unchanged." if others else "")
        carried = []
        if matte:  # move-exp v1: props the character uses (its chair, the laptop it types on) must move WITH it, or
            # the pasted character floats chairless / the old laptop edge comes back. Props mostly inside its box.
            for (img, o), ob in self.obj_box.items():
                ix = max(0, min(ob[2], b[2]) - max(ob[0], b[0])) * max(0, min(ob[3], b[3]) - max(ob[1], b[1]))
                if img == str(src) and ix > 0.5 * area(ob) and not any(u in o for u in UNCOUNTABLE):
                    carried.append(o)
        what = NAME[who] + "".join(f", its {o}" for o in carried)
        if carried:  # cut and hole cover the character plus the props it carries
            cb = [self.obj_box[(str(src), o)] for o in carried]
            b = (min([b[0]] + [c[0] for c in cb]), min([b[1]] + [c[1] for c in cb]),
                 max([b[2]] + [c[2] for c in cb]), max([b[3]] + [c[3] for c in cb]))
            x0, y0, x1, y1 = (max(0, int((b[0] - m) * W)), max(0, int((b[1] - m) * H)),
                              min(W, int((b[2] + m) * W)), min(H, int((b[3] + m) * H)))
            cut = im.crop((x0, y0, x1, y1))
        self.edit(src, f"Remove {what} from this panel completely and draw the background that was behind it "
                       f"(wall, whiteboard, window, desk) continuing the existing lines.{keep} Keep everything else "
                       "unchanged. Same monochrome graphite pencil and ink style. No text, no speech bubbles.",
                  seed, plate, tone_ref=src)
        hole = (max(0, b[0] - .03), max(0, b[1] - .03), min(1, b[2] + .03), min(1, b[3] + .03))
        restore(src, plate, [hole])
        canvas = Image.open(plate).convert("RGB")
        alpha = None
        if matte:
            cbx = boxes[who]["box"]
            alpha = diff_matte(im.crop((x0, y0, x1, y1)), canvas.crop((x0, y0, x1, y1)),
                               (max(0, int(cbx[0] * W) - x0), max(0, int(cbx[1] * H) - y0),
                                int(cbx[2] * W) - x0, int(cbx[3] * H) - y0))
        for o in others:  # the other character must not be touched by the removal (overlapping boxes)
            ob = boxes[o]["box"]
            ox0, oy0, ox1, oy1 = int(ob[0] * W), int(ob[1] * H), int(ob[2] * W), int(ob[3] * H)
            ix0, iy0, ix1, iy1 = max(x0, ox0), max(y0, oy0), min(x1, ox1), min(y1, oy1)
            if ix1 > ix0 and iy1 > iy0:  # matte mode: not where the moving character was (move-exp: the
                # dragon's old raised arm came back inside the panda's box -> extra arm, 4/4)
                keep_m = None if alpha is None else Image.eval(
                    alpha.crop((ix0 - x0, iy0 - y0, ix1 - x0, iy1 - y0)), lambda v: 255 - v)
                canvas.paste(im.crop((ix0, iy0, ix1, iy1)), (ix0, iy0), keep_m)
        nw, nh = int(cut.width * scale), int(cut.height * scale)
        cx = (x0 + x1) / 2 + dx * W
        px, py = int(cx - nw / 2), y1 - nh
        if matte:  # move-exp: the rectangle carried the laptop / frame corner -> doubled props and stubs (4/4)
            alpha.save(out.with_name(out.stem + "__matte.png"))
            import numpy as np  # Codex 2026-12-15: log how much of each overlapping prop the matte would carry
            am = np.asarray(alpha) > 127
            cover = {}
            for (img, o), ob in self.obj_box.items():
                if img != str(src):
                    continue
                ox0, oy0, ox1, oy1 = (max(x0, int(ob[0] * W)), max(y0, int(ob[1] * H)),
                                      min(x1, int(ob[2] * W)), min(y1, int(ob[3] * H)))
                full = max(1, (int(ob[2] * W) - int(ob[0] * W)) * (int(ob[3] * H) - int(ob[1] * H)))
                if ox1 > ox0 and oy1 > oy0:
                    cover[o] = round(float(am[oy0 - y0:oy1 - y0, ox0 - x0:ox1 - x0].sum()) / full, 3)
            matte_cover = cover
            mask = alpha.resize((nw, nh), Image.LANCZOS)
            f = 4
        else:
            f = max(6, int(min(nw, nh) * 0.06))
            mask = Image.new("L", (nw, nh), 0)
            ImageDraw.Draw(mask).rectangle((f, f, nw - 1 - f, nh - 1), fill=255)
            mask = mask.filter(ImageFilter.GaussianBlur(f / 2))
        cut = cut.resize((nw, nh), Image.LANCZOS)
        canvas.paste(cut, (px, py), mask)
        pp = out.with_name(out.stem + "__comp.png")
        canvas.save(pp)
        self.edit(pp, "Clean up this pencil comic panel: blend any visible seams and cut edges around the character "
                      "into the surrounding background so it looks like one seamless drawing. Keep both characters, "
                      "their size, position, pose and face exactly unchanged. Do not add objects. Same monochrome "
                      "graphite pencil and ink style. No text, no speech bubbles.", seed, out, tone_ref=src)
        bw = 0.04  # the blend may only change a band around the pasted rectangle
        paste = (max(0, px / W - bw), max(0, py / H - bw), min(1, (px + nw) / W + bw), min(1, (py + nh) / H + bw))
        restore(pp, out, [paste])
        mg = 0.05
        self.seam_region[str(out)] = (max(0, min(x0, px) / W - mg), max(0, min(y0, py) / H - mg),
                                      min(1, max(x1, px + nw) / W + mg), min(1, max(y1, py + nh) / H + mg))
        self.tone_log.setdefault(str(out), {})["method"] = "remove-matte" if matte else "remove-paste"
        self.tone_log[str(out)]["carried"] = carried
        if matte:
            self.tone_log[str(out)]["matte_cover"] = matte_cover
        return round(time.time() - t, 2)

    def write_manifest(self, out: Path, placed, edited=None):
        """Loop route (notes/plan-layers-loop-route.md): the candidate's own manifest = the current manifest with each
        layer's new placement (full-precision scale, int x/y, placed rgba), a removed layer dropped, an edited layer's
        source swapped; `parent` = the current manifest. A later run continues from it (--start cand --layers it)."""
        by = {q["id"]: q for q in placed}
        new = {k: v for k, v in self.layers.items() if k not in ("layers", "parent")}
        new["parent"], new["layers"] = self.layers_path, []
        for L in self.layers["layers"]:
            if L["id"] in by:
                q = by[L["id"]]
                e = {**L, "scale": q["scale_full"], "x": q["x"], "y": q["y"], "z": q["z"], "rgba": q["rgba"],
                     "x_full": q.get("x_full", L.get("x_full", q["x"])), "y_full": q.get("y_full", L.get("y_full", q["y"]))}
                if edited and L["id"] == edited[0]:
                    e["layer"] = edited[1]
                new["layers"].append(e)
        mp = out.with_name(out.stem + "__layers.json")
        mp.write_text(json.dumps(new, indent=2))
        return mp

    def layer_exact(self, img: Path):
        """In-loop exactness guard: the candidate (after any restore) must equal the recomposite of its own manifest
        built from the SOURCE layers (what the next layer step will rebuild), max |diff| 0. None if no manifest."""
        mp = Path(img).with_name(Path(img).stem + "__layers.json")
        if not mp.exists():
            return None
        import numpy as np
        a = np.asarray(recompose(json.loads(mp.read_text()))).astype(int)
        b = np.asarray(Image.open(img).convert("RGB")).astype(int)
        return int(np.abs(a - b).max())

    def layer_move(self, src: Path, who: str, boxes: dict, scale: float, dx: float, seed: int, out: Path):
        """Layered panels Phase 2 (notes/plan-layered-panels.md): the panel is plate + RGBA character layers
        (self.layers = Phase 1 manifest). Move/resize = re-place the character's ORIGINAL layer image (no cut-off edge)
        scaled about the bottom-centre of its judge box and shifted by dx, then recomposite in z order. Optional band
        harmonize (self.layer_harmonize == "band"): one 4B edit restored to a band around the layers' alpha edges."""
        from tone_match import curve
        man = self.layers
        if Path(src).resolve() != Path(self.layers_start).resolve():
            raise SystemExit("layers mode: src must be the manifest's start composite (no chaining yet)")
        t = time.time()
        plate = Image.open(man["plate"]).convert("RGB")
        W, H = plate.size
        g = man["plate_tone"]["gamma"]
        canvas = (curve(plate, g) if abs(g - 1.0) > 1e-6 else plate).convert("RGBA")
        b = boxes[who]["box"]
        ax, ay = (b[0] + b[2]) / 2 * W, b[3] * H
        placed = []
        for L in sorted(man["layers"], key=lambda L: L["z"]):
            s_, x_, y_ = L["scale"], L.get("x_full", L["x"]), L.get("y_full", L["y"])  # full precision (Codex diff 3)
            if L["id"] == who:
                x_, y_, s_ = ax + (x_ - ax) * scale + dx * W, ay + (y_ - ay) * scale, s_ * scale
            src_l = Image.open(L["layer"]).convert("RGBA")
            src_l = src_l.resize((max(1, int(src_l.width * s_)), max(1, int(src_l.height * s_))), Image.LANCZOS)  # int() as in Phase 1 compose
            x0, y0 = int(round(x_)), int(round(y_))
            full = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            cx0, cy0 = max(0, -x0), max(0, -y0)
            full.paste(src_l.crop((cx0, cy0, min(src_l.width, W - x0), min(src_l.height, H - y0))), (x0 + cx0, y0 + cy0))
            fp = out.with_name(out.stem + f"__{L['id']}-rgba.png")
            full.save(fp)
            placed.append({"id": L["id"], "rgba": str(fp), "scale": round(s_, 4), "x": x0, "y": y0, "z": L["z"],
                           "scale_full": s_, "x_full": float(x_), "y_full": float(y_)})
            canvas = Image.alpha_composite(canvas, full)
        comp = canvas.convert("RGB")
        nb = (ax + (b[0] * W - ax) * scale + dx * W, ay + (b[1] * H - ay) * scale,
              ax + (b[2] * W - ax) * scale + dx * W, b[3] * H)
        mg = 0.05
        # S2 Phase 2: the judge box misses parts of a layer (the dragon's chair back), so restoring outside it pasted a
        # translucent sliver of the old chair back. Pixels change only where the moved layer's alpha was or is: use the
        # union of its old and new alpha bboxes + 4 sigma of restore()'s feather (0.015 * max(W, H)) on each axis, so
        # the restored candidate equals the composite (Codex: 0.05 * H was only ~2.2 sigma vertically).
        bbs = [Image.open(r).getchannel("A").getbbox() for r in
               (next(L["rgba"] for L in man["layers"] if L["id"] == who), next(x["rgba"] for x in placed if x["id"] == who))]
        bbs = [q for q in bbs if q]  # getbbox() is None for an empty layer
        if bbs:
            mx_, my_ = 4 * 0.015 * max(W, H) / W, 4 * 0.015 * max(W, H) / H
            self.seam_region[str(out)] = (max(0, min(q[0] for q in bbs) / W - mx_), max(0, min(q[1] for q in bbs) / H - my_),
                                          min(1, max(q[2] for q in bbs) / W + mx_), min(1, max(q[3] for q in bbs) / H + my_))
        else:
            self.seam_region[str(out)] = (max(0, min(b[0], nb[0] / W) - mg), max(0, min(b[1], nb[1] / H) - mg),
                                          min(1, max(b[2], nb[2] / W) + mg), min(1, max(b[3], nb[3] / H) + mg))
        info = {"method": "layers", "harmonize": self.layer_harmonize, "placed": placed, "new_box": [round(v, 1) for v in nb]}
        if self.layer_harmonize == "none":  # a band harmonize is not a pure recomposite: no manifest
            info["manifest"] = str(self.write_manifest(out, placed))
        if self.layer_harmonize == "band":
            import numpy as np
            from layers_phase1 import HARM, masks
            cp = out.with_name(out.stem + "__comp.png")
            comp.save(cp)
            r = self.generator("edit4b").generate_image(seed=seed, prompt=HARM, image_paths=[str(cp)], width=W, height=H,
                                                        num_inference_steps=4)
            ed, tinfo = tone_to(r.image.convert("RGB"), comp)
            _, soft = masks({"layers": [{"rgba": x["rgba"]} for x in placed]}, "band", root=Path("."), size=(W, H))
            a_, b_ = np.asarray(comp).astype(np.float32), np.asarray(ed).astype(np.float32)
            comp = Image.fromarray((a_ * (1 - soft[..., None]) + b_ * soft[..., None]).round().astype(np.uint8))
            info["tone"] = tinfo
        comp.save(out)
        self.tone_log[str(out)] = info
        return round(time.time() - t, 2)

    def layer_edit(self, src: Path, who: str, instr: str, kind: str, seed: int, out: Path):
        """Layered panels Phase 3 (notes/plan-layers-phase3.md, Codex-reviewed): a removal or an expression / gesture
        edit of ONE character layer. remove = recomposite without the layer (its baked props go with it). expression /
        gesture = one 4B + A5 edit of the layer's green-key source, tone_to back, chroma_matte, then the new layer is
        the original outside a region (expression: the layer's judge head box + 0.03, feathered; gesture: the whole
        layer), mixed premultiplied on RGB + alpha, placed with the manifest's scale/x/y and recomposited. Outside the
        logged panel region the candidate equals the start composite (checked by check_layer_exact.py)."""
        import numpy as np
        from PIL import ImageFilter
        from tone_match import curve, lab
        man = self.layers
        if Path(src).resolve() != Path(self.layers_start).resolve():
            raise SystemExit("layers mode: src must be the manifest's start composite (no chaining yet)")
        t = time.time()
        plate = Image.open(man["plate"]).convert("RGB")
        W, H = plate.size
        g = man["plate_tone"]["gamma"]
        canvas = (curve(plate, g) if abs(g - 1.0) > 1e-6 else plate).convert("RGBA")
        L0 = next(L for L in man["layers"] if L["id"] == who)
        info = {"method": "layers", "op": kind, "who": who}
        edited = None
        if kind == "remove":
            ab = Image.open(L0["rgba"]).getchannel("A").getbbox()  # the placed layer of the start composite
            reg_px = ab or (0, 0, 0, 0)
        else:
            lp = Path(L0["layer"])
            srcg = lp.parent.parent / lp.name.replace("__layer.png", ".png")  # green-key generation the matte came from
            assert srcg.exists(), srcg
            gim = Image.open(srcg).convert("RGB")
            v2 = getattr(self, "layer_edit_version", 1) >= 2
            prompt = (f"{with_detail(instr, getattr(self, 'expr_detail', False))}. Keep {NAME[who]}'s identity, pose, body, outfit, size and position exactly unchanged. "
                      + ("Keep the face and facial expression exactly unchanged. " if v2 and kind == "gesture" else "")
                      + "Keep the plain flat green background. Same graphite pencil and ink style. No text.")
            r = self.generator("edit4b").generate_image(seed=seed, prompt=prompt, image_paths=[str(srcg)],
                                                        width=gim.width, height=gim.height, num_inference_steps=4)
            from layers import chroma_matte
            orig = Image.open(lp).convert("RGBA")
            lw, lh = orig.size
            sig = 0.015 * max(lw, lh)
            if kind == "expression":
                hb, m_ = L0["layer_head"], 0.03
                box = (int(max(0, hb[0] - m_) * lw), int(max(0, hb[1] - m_) * lh),
                       int(min(1, hb[2] + m_) * lw), int(min(1, hb[3] + m_) * lh))
            else:
                box = (0, 0, lw, lh)
            raw = r.image.convert("RGB")
            ed, tinfo = tone_to(raw, gim)  # v1 rule: whole green-key image (mostly key)
            if v2:  # Phase 3 v2 (Codex-reviewed): gamma on CHARACTER pixels inside the region, scored after chroma_matte
                ed, tinfo = char_tone(raw, gim, orig, box, chroma_matte, whole=tinfo)
            ed.save(out.with_name(out.stem + "__green.png"))
            _, ed_layer, mst = chroma_matte(ed)
            assert orig.size == ed_layer.size, (orig.size, ed_layer.size)
            if kind == "expression":
                mk = Image.new("L", orig.size, 0)
                ImageDraw.Draw(mk).rectangle(box, fill=255)
                m = np.asarray(mk.filter(ImageFilter.GaussianBlur(sig))).astype(np.float32) / 255.0
                ext = (max(0, box[0] - 4 * sig), max(0, box[1] - 4 * sig), min(lw, box[2] + 4 * sig), min(lh, box[3] + 4 * sig))
            else:
                m = np.ones((lh, lw), np.float32)
                ext = box
            o, e = np.asarray(orig).astype(np.float32) / 255.0, np.asarray(ed_layer).astype(np.float32) / 255.0
            a_ = o[..., 3] * (1 - m) + e[..., 3] * m  # premultiplied mix: transparent pixels' grey must not bleed in
            pm = o[..., :3] * o[..., 3:] * (1 - m[..., None]) + e[..., :3] * e[..., 3:] * m[..., None]
            rgb = np.where(a_[..., None] > 1e-6, pm / np.maximum(a_[..., None], 1e-6), 0)
            new = np.dstack([rgb, a_])
            edited = Image.fromarray((np.clip(new, 0, 1) * 255).round().astype(np.uint8), "RGBA")
            ep = out.with_name(out.stem + f"__{who}-layer.png")
            edited.save(ep)
            # no-op metric (pre-registered 2.0): alpha-weighted mean |dL| inside the hard region, original layer vs the
            # pure edited layer (not the feather-mixed one: Codex diff review 2)
            bx = (slice(box[1], box[3]), slice(box[0], box[2]))
            w8 = np.maximum(o[..., 3], e[..., 3])[bx]
            dl = np.abs(lab(orig.convert("RGB"))[..., 0] - lab(ed_layer.convert("RGB"))[..., 0])[bx]
            dL = float((dl * w8).sum() / max(w8.sum(), 1e-6))
            info.update({"edit_tone": tinfo, "matte": mst, "layer_region": list(box), "mean_dL": round(dL, 2),
                         "noop": dL < 2.0, "alpha_ratio_in_region": round(float(a_[bx].sum() / max(o[..., 3][bx].sum(), 1e-6)), 4),
                         "edited_layer": str(ep), "green": str(out.with_name(out.stem + "__green.png"))})
            sc_ = L0["scale"]
            reg_px = (L0["x"] + ext[0] * sc_, L0["y"] + ext[1] * sc_, L0["x"] + ext[2] * sc_, L0["y"] + ext[3] * sc_)
        placed = []
        for L in sorted(man["layers"], key=lambda L: L["z"]):
            if kind == "remove" and L["id"] == who:
                continue
            src_l = edited if (edited is not None and L["id"] == who) else Image.open(L["layer"]).convert("RGBA")
            s_ = L["scale"]
            src_l = src_l.resize((max(1, int(src_l.width * s_)), max(1, int(src_l.height * s_))), Image.LANCZOS)
            x0, y0 = int(L["x"]), int(L["y"])
            full = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            cx0, cy0 = max(0, -x0), max(0, -y0)
            full.paste(src_l.crop((cx0, cy0, min(src_l.width, W - x0), min(src_l.height, H - y0))), (x0 + cx0, y0 + cy0))
            fp = out.with_name(out.stem + f"__{L['id']}-rgba.png")
            full.save(fp)
            placed.append({"id": L["id"], "rgba": str(fp), "scale": s_, "x": x0, "y": y0, "z": L["z"], "scale_full": s_})
            canvas = Image.alpha_composite(canvas, full)
        comp = canvas.convert("RGB")
        comp.save(out)
        d = np.abs(np.asarray(comp).astype(int) - np.asarray(Image.open(src).convert("RGB")).astype(int)).max(2)
        ys, xs = np.nonzero(d)
        region = [max(0, reg_px[0] - 1) / W, max(0, reg_px[1] - 1) / H, min(W, reg_px[2] + 1) / W, min(H, reg_px[3] + 1) / H]
        info["manifest"] = str(self.write_manifest(out, placed, (who, info["edited_layer"]) if edited is not None else None))
        info.update({"placed": placed, "region_panel": [round(v, 4) for v in region],
                     "changed_bbox": [int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1] if len(xs) else None})
        if len(xs):  # restore region = changed pixels + 4 sigma of restore()'s feather (as layer_move) -> --restore no-op
            mx_, my_ = 4 * 0.015 * max(W, H) / W, 4 * 0.015 * max(W, H) / H
            self.seam_region[str(out)] = (max(0, xs.min() / W - mx_), max(0, ys.min() / H - my_),
                                          min(1, (xs.max() + 1) / W + mx_), min(1, (ys.max() + 1) / H + my_))
        self.tone_log[str(out)] = info
        return round(time.time() - t, 2)

    def crop_turn(self, src: Path, who: str, boxes: dict, side: str, seed: int, out: Path, rnd: int, instr: str):
        """Turn one character by editing only its own region (4B + A5 edit on the crop + direction-matched profile
        ref), then paste back with a feathered mask. Layout, the other character and the props stay untouched.
        (Trial 2b: a whole-panel FLUX 3 re-draw changed composition and style; trial 1: whole-panel edits barely
        changed the pose.)"""
        from PIL import ImageFilter
        im = Image.open(src).convert("RGB")
        W, H = im.size
        b = boxes[who]["box"]
        m = 0.04
        x0, y0, x1, y1 = (max(0, int((b[0] - m) * W)), max(0, int((b[1] - m) * H)),
                          min(W, int((b[2] + m) * W)), min(H, int((b[3] + m) * H)))
        crop = im.crop((x0, y0, x1, y1))
        crop = crop.resize((max(256, crop.width // 16 * 16), max(256, crop.height // 16 * 16)))
        cp = out.with_name(out.stem + "__crop-in.png")
        crop.save(cp)
        oc = out.with_name(out.stem + "__crop.png")
        firm = "" if rnd == 1 else " The turn must be obvious: a clear side view."
        pose = self.pose(cp, who)  # trial 2c: turns dropped the raised finger / thumbs-up and the smile
        dt = self.edit(cp, f"Redraw {NAME[who]} turned to face the {side} edge of the picture (the viewer's {side}), in "
                           f"a clear {side}-facing profile like the second reference image: head, snout or face and "
                           f"chest point {side}.{firm} Keep the same expression and gesture: {pose}. Same size and "
                           "place in the frame, same outfit, same furniture and background, same graphite pencil and "
                           "ink style. No text.",
                       seed, oc, refs=[self.facing_ref(who, side)])
        new = Image.open(oc).convert("RGB").resize((x1 - x0, y1 - y0), Image.LANCZOS)
        f = max(8, int(min(new.size) * 0.05))
        mask = Image.new("L", new.size, 0)
        ImageDraw.Draw(mask).rectangle((f if x0 > 0 else 0, f if y0 > 0 else 0, new.width - 1 - (f if x1 < W else 0),
                                        new.height - 1 - (f if y1 < H else 0)), fill=255)
        mask = mask.filter(ImageFilter.GaussianBlur(f / 2))
        im.paste(new, (x0, y0), mask)
        im.save(out)
        self.tone_log[str(out)] = {**self.tone_log.get(str(oc), {}), "pose": pose}
        return dt

    def pose(self, crop: Path, who: str) -> str:
        """Short judge description of the character's expression and hands, to restate in a turn prompt."""
        key = (__import__("hashlib").sha1(Image.open(crop).tobytes()).hexdigest(), who)  # full digest (codex review)
        if key not in self.pose_cache:
            txt, _ = self.judge.ask(crop, f"In under 15 words, describe {NAME[who]}'s facial expression and exactly what "
                                          "its hands are doing (e.g. 'smiling, right hand thumbs-up, left hand on "
                                          "laptop').", max_tokens=40)
            self.pose_cache[key] = txt.strip().strip(".").replace("\n", " ")[:140]
            print(f"[loop] pose({who}): {self.pose_cache[key]}", flush=True)
        return self.pose_cache[key]

    def facing_ref(self, who: str, side: str) -> str:
        """Profile reference crop for `who`, mirrored when needed so it faces `side` (direction asked to the judge)."""
        src = ROOT / "data/refs" / f"{POSE_REFS[(who, side)]}.png"
        dst = ROOT / "data/refs/facing" / f"{src.stem}__{side}.png"
        if not dst.exists():
            dst.parent.mkdir(parents=True, exist_ok=True)
            r = self.judge.yesno(src, f"Is the character facing toward the {side} side of the image?")
            im = Image.open(src)
            (im if r["answer"] else im.transpose(Image.FLIP_LEFT_RIGHT)).save(dst)
        return str(dst)

    def outpaint(self, src: Path, scale: float, anchor: str, seed: int, out: Path):
        from outpaint_panel import PROMPT, pad
        padded = pad(Image.open(src).convert("RGB"), scale, anchor)
        pp = out.with_name(out.stem + "__pad.png")
        padded.save(pp)
        return self.edit(pp, PROMPT, seed, out, tone_ref=src)

    def boxes(self, img: Path):
        res = self.judge.locate(img)
        return {c["label"]: c for c in res.get("chars", []) if c.get("box")}, res.get("s")

    def inventory(self, img: Path):
        import json as _j
        txt, _ = self.judge.ask(img, "List the distinct objects in this picture (not the characters themselves), as a "
                                     "JSON array of short nouns.", max_tokens=80, prefill="[")
        try:
            objs = [str(o).lower() for o in _j.loads(txt) if isinstance(o, str)]
        except Exception:
            objs = []
        skip = ("panda", "dragon", "glasses", "spectacles", "hoodie", "thumbs", "hand", "paw", "claw", "horn", "scale")
        objs = [o for o in dict.fromkeys(objs) if not any(k in o for k in skip)][:8]
        # the list itself can hallucinate (8B listed a "window" in a panel with none): keep only objects confirmed on
        # a crop of their own box (Codex review: evidence from a crop that contains the object). Boxes kept for
        # the lost-object check and for restore.
        keep = []
        for o in objs:
            b = self.judge.object_box(img, o)
            if b and self.judge.yesno(crop_to(img, b, 0.03), f"Is there a {o} in this picture?")["answer"]:
                keep.append(o)
                self.obj_box[(str(img), o)] = b
            else:
                print(f"[loop] inventory: dropped unconfirmed '{o}' box={b}", flush=True)
        return keep

    def guards(self, start: Path, cand: Path, instr: str, objs, composite: bool, turn: bool = False,
               pose: str | None = None, box=None):
        """Things the judge must confirm did NOT happen: unrequested changes, lost objects, paste seams."""
        t = time.time()
        out = {}
        r = self.judge.compare(start, cand, "Image 1 is the original comic panel and image 2 is an edited version. "
                                            f"The requested edit was: \"{instr}\". Apart from that requested edit, "
                                            "was any other object added, removed or clearly changed in image 2?")
        out["other_change"] = r["answer"]
        low = instr.lower()
        tb = self.target_box.get(str(cand))  # the removed object under another name ("cup" for "mug") may go
        same = lambda o: bool(tb and (ob := self.obj_box.get((str(start), o))) and iou(ob, tb) > 0.3)  # noqa: E731
        out["lost_objects"] = [o for o in objs if not mentioned(o, low) and not same(o)
                               and not self.judge.yesno(cand, f"Is there a {o} in this picture?")["answer"]
                               and not (self.obj_box.get((str(start), o)) and self.judge.yesno(
                                   crop_to(cand, self.obj_box[(str(start), o)], 0.03),
                                   f"Is there a {o} in this picture?")["answer"])
                               and self.judge.compare(start, cand, f"Image 1 is the original, image 2 the edited "
                                                      f"version. Is there a {o} in image 1 that is missing from "
                                                      "image 2?")["answer"]]  # confirm: single-image answers flip
        if composite:  # ask on a close-up of the touched region: small stubs are invisible at panel scale (2c)
            reg = self.seam_region.get(str(cand))
            tgt = cand
            if reg:
                im = Image.open(cand)
                W, H = im.size
                tgt = Path(cand).with_name(Path(cand).stem + "__seamq.png")
                im.crop((int(reg[0] * W), int(reg[1] * H), int(reg[2] * W), int(reg[3] * H))).save(tgt)
            out["seam"] = self.judge.yesno(tgt, "Look carefully for editing artifacts: is there a visible rectangular "
                                                "seam, a pasted patch with straight cut edges, a smudged blank patch, "
                                                "a duplicated object edge, or a line that stops abruptly in this "
                                                "drawing?")["answer"]
        if composite and self.seam_region.get(str(cand)):  # trial 4: whiteboard-frame stubs passed the 1-image ask
            reg = self.seam_region[str(cand)]
            a, b = crop_to(start, reg, 0), crop_to(cand, reg, 0)
            out["bg_broken"] = self.judge.compare(a, b, "Image 1 is part of the original panel; image 2 is the same part "
                                                  "after one character was moved or resized. Ignoring the character "
                                                  "itself, is any background line in image 2 (whiteboard or frame "
                                                  "edge, skyline, desk edge, laptop) broken, duplicated, or ending "
                                                  "abruptly where it did not in image 1?")["answer"]
        if composite and self.seam_region.get(str(cand)):  # 1b (Codex 2026-12-15): full-panel counts of the objects
            reg = self.seam_region[str(cand)]                 # near the moved character; fail closed if unparsable
            near = [o for o in objs if not any(u in o for u in UNCOUNTABLE) and (ob := self.obj_box.get((str(start), o)))
                    and ob[0] < reg[2] and ob[2] > reg[0] and ob[1] < reg[3] and ob[3] > reg[1]]
            out["counts"] = {o: (self.judge.count(start, o), self.judge.count(cand, o)) for o in near}
            out["count_changed"] = [o for o, (a, b) in out["counts"].items() if a is None or b is None or a != b]
        if turn and pose and box:  # specific: is the described gesture still there (2c/3: thumbs-up lost, missed)
            r = self.judge.yesno(crop_to(cand, box, 0.04), f"Look at the character's hands. Is it doing this: {pose}?")
            out["gesture_kept"] = r["answer"]
        if turn:  # the turn must keep expression and gesture
            out["pose_lost"] = self.judge.compare(start, cand, "Image 1 is the original, image 2 the edited version "
                                                  "where one character was turned. Apart from the turn, did that "
                                                  "character lose its gesture (e.g. a raised finger or thumbs-up "
                                                  "disappeared) or clearly change its facial expression?")["answer"]
        out["guards_s"] = round(time.time() - t, 2)
        return out

    def flags(self, img: Path, chars):
        char = "duo" if len(chars) > 1 else chars[0]
        cap = ", ".join({"panda": "dvpnda panda", "dragon": "vbdrgn wingless dragon"}[c] for c in chars)
        res = self.judge.checklist(img, cap, char)
        return [f for f in res.get("flags", []) if f.startswith(ANATOMY)], res.get("s")

    def identity(self, img: Path, who: str, box):
        from score import id_scores
        im = Image.open(img).convert("RGB")
        if box:
            W, H = im.size
            im = im.crop((int(box[0] * W), int(box[1] * H), int(box[2] * W), int(box[3] * H)))
        return id_scores(im, who)["id_margin"]


def crop_to(img, box, margin=0.03):
    """Save a crop of `img` around a 0-1 box (+margin) next to it; returns the crop path (for judge questions)."""
    im = Image.open(img)
    W, H = im.size
    b = (max(0, box[0] - margin), max(0, box[1] - margin), min(1, box[2] + margin), min(1, box[3] + margin))
    q = Path(img).with_name(Path(img).stem + f"__q{abs(hash((str(img), tuple(b)))) % 10**6}.png")
    im.crop((int(b[0] * W), int(b[1] * H), int(b[2] * W), int(b[3] * H))).save(q)
    return q


def diff_matte(orig, plate, hull_box=None):
    """Character alpha from (original crop, same crop of the removal plate): pixels the removal changed are the
    character; props and background lines that the plate kept are not carried along (fixes-2 move-exp)."""
    import cv2
    import numpy as np
    a = cv2.cvtColor(np.asarray(orig), cv2.COLOR_RGB2LAB).astype(np.float32)
    b = cv2.cvtColor(np.asarray(plate), cv2.COLOR_RGB2LAB).astype(np.float32)
    d = cv2.GaussianBlur(np.linalg.norm(a - b, axis=2), (0, 0), 2)
    d8 = np.clip(d * 255 / max(d.max(), 1e-6), 0, 255).astype(np.uint8)
    _, m = cv2.threshold(d8, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9))
    m = cv2.morphologyEx(cv2.morphologyEx(m, cv2.MORPH_CLOSE, k, iterations=2), cv2.MORPH_OPEN, k)
    n, lab, stats, _ = cv2.connectedComponentsWithStats(m)
    if n > 1:  # keep the largest component (the character), fill its holes
        big = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
        m = np.where(lab == big, 255, 0).astype(np.uint8)
    hm = m.copy()
    if hull_box:  # hull only over the character itself (pixels), not over carried props and the wall between
        hx0, hy0, hx1, hy1 = hull_box
        hm[:] = 0
        hm[hy0:hy1, hx0:hx1] = m[hy0:hy1, hx0:hx1]
    cs, _ = cv2.findContours(hm, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if cs:  # white panda face on a white wall differs too little: fill the convex hull of what was found
        cv2.drawContours(m, [cv2.convexHull(np.vstack(cs))], -1, 255, -1)
    return Image.fromarray(cv2.GaussianBlur(m, (0, 0), 3))


def crop_zoom(src: Path, box, factor: float, out: Path):
    """'Make X bigger' on a single-character panel: deterministic crop around the character, scaled back to the panel
    size (trial 3: the editor's 'zoom in' gave extreme close-ups, 0/4 acceptable). Pixels only: identity unchanged."""
    im = Image.open(src).convert("RGB")
    W, H = im.size
    cw, ch = W / factor, H / factor
    cx, cy = (box[0] + box[2]) / 2 * W, (box[1] + box[3]) / 2 * H
    x0 = min(max(0, cx - cw / 2), W - cw)
    y0 = min(max(0, cy - ch / 2), H - ch)
    im.crop((int(x0), int(y0), int(x0 + cw), int(y0 + ch))).resize((W, H), Image.LANCZOS).save(out)


def mentioned(obj: str, instr_low: str) -> bool:
    """Is this inventory object named in the instruction (any word, singular/plural)? Such objects may change."""
    words = set(re.findall(r"[a-z]+", instr_low))
    return any(w in words or w.rstrip("s") in words or w + "s" in words for w in re.findall(r"[a-z]+", obj))


EXPR_DETAIL = {  # notes/plan-expression-detail.md (pre-registered; --expr-detail, editor prompt only)
    "surprised": "Surprised means: eyes wide open with the whites visible all around the pupils, brow ridges raised "
                 "high, mouth slightly open.",
    "smile": "A smile means: the corners of the mouth turned up, cheeks lifted, eyes relaxed.",
}


def with_detail(instr: str, on: bool) -> str:
    """Editor-prompt text for an instruction: the instruction plus the visible features of any EXPR_DETAIL word."""
    if not on:
        return instr
    extra = [v for k, v in EXPR_DETAIL.items() if re.search(rf"\b{k}", instr.lower())]
    return instr + (". " + " ".join(extra) if extra else "")


def recompose(man):
    """Plate (toned) + every layer's SOURCE image placed as layer_move/layer_edit/compose do it: resize to
    int(w * scale), paste at int x/y, alpha-composite in z order."""
    from tone_match import curve
    plate = Image.open(man["plate"]).convert("RGB")
    W, H = plate.size
    g = man["plate_tone"]["gamma"]
    canvas = (curve(plate, g) if abs(g - 1.0) > 1e-6 else plate).convert("RGBA")
    for L in sorted(man["layers"], key=lambda L: L["z"]):
        im = Image.open(L["layer"]).convert("RGBA")
        im = im.resize((max(1, int(im.width * L["scale"])), max(1, int(im.height * L["scale"]))), Image.LANCZOS)
        x0, y0 = int(L["x"]), int(L["y"])
        full = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        cx0, cy0 = max(0, -x0), max(0, -y0)
        full.paste(im.crop((cx0, cy0, min(im.width, W - x0), min(im.height, H - y0))), (x0 + cx0, y0 + cy0))
        canvas = Image.alpha_composite(canvas, full)
    return canvas.convert("RGB")


def route(move_method: str, T, src: Path):
    """--move-method auto (opt-in): layer route while the current image is the composite of the current manifest,
    else blend (logged). Any other method is used as given (unchanged behaviour)."""
    if move_method != "auto":
        return move_method, None
    if not T.layers:
        return "blend", "auto: no --layers"
    if Path(src).resolve() != Path(T.layers_start).resolve():
        return "blend", "layers_disabled: the current image is not the manifest composite (after a non-layer edit)"
    return "layers", None


GESTURE = ("point", "points", "pointing", "raise", "raises", "wave", "waves", "hand", "hands", "arm", "arms")


def layer_op(instr: str, who):
    """Phase 3 layer route (only with --move-method layers; parse() and the blend path are unchanged): 'remove' when
    the instruction removes the named character itself, 'gesture' for point/raise/wave/hand/arm, 'expression' for EXPR
    words, else None (falls through to the existing paths)."""
    t = instr.lower()
    if not who:
        return None
    if re.search(rf"\b(?:remove|delete|take away)\s+(?:the\s+)?{who}\b\s*$", t):
        return "remove"
    if any(re.search(rf"\b{w}\b", t) for w in GESTURE):
        return "gesture"
    if any(w in t for w in EXPR):
        return "expression"
    return None


def char_tone(raw, src, orig_layer, box, chroma_matte, whole=None, n=512):
    """Phase 3 v2: the gamma (tone_to's grid, tone_match.curve) whose CHARACTER pixels inside `box` (layer px) best match
    the source's: Lab-L histograms (32 bins) over (box & source-layer alpha > 0.5) in the source vs (box & alpha > 0.5
    of chroma_matte(curve(raw, g))) for each g, on n-px copies. Returns the full-size toned raw edit and info."""
    import numpy as np
    from tone_match import curve, lab
    W0, H0 = raw.size
    s = n / max(W0, H0)
    w, h = max(1, round(W0 * s)), max(1, round(H0 * s))
    R = np.zeros((h, w), bool)
    x0, y0 = min(w, max(0, int(box[0] * s))), min(h, max(0, int(box[1] * s)))
    x1, y1 = min(w, max(0, int(np.ceil(box[2] * s)))), min(h, max(0, int(np.ceil(box[3] * s))))
    R[y0:y1, x0:x1] = True
    assert R.any(), box  # empty region after clamping (Codex v2 diff review 1)
    ss = src.resize((w, h))  # source side through the same chroma_matte as the candidates (Codex v2 diff review 2)
    sa = np.asarray(chroma_matte(ss)[0]) > 127
    hist = lambda v: (lambda c: c / max(c.sum(), 1))(np.histogram(v, bins=32, range=(0, 100))[0])
    target = hist(lab(ss)[..., 0][R & sa])
    rs = raw.resize((w, h))

    def dist(g):
        c = rs if abs(g - 1.0) < 1e-6 else curve(rs, g)
        a = np.asarray(chroma_matte(c)[0]) > 127
        return float(np.abs(hist(lab(c)[..., 0][R & a]) - target).sum())
    best = float(min(np.arange(0.7, 1.81, 0.05), key=dist))
    info = {"gamma": round(best, 2), "method": "char", "tone_before": round(dist(1.0), 4), "tone_after": round(dist(best), 4),
            "char_px_src": int((R & sa).sum()), "whole_image_rule": whole}
    return (raw if abs(best - 1.0) < 1e-6 else curve(raw, best)), info


def tone_to(img, ref):
    """Gamma (tone_match.curve, paper range protected) that brings img's lightness histogram closest to ref's."""
    import numpy as np
    from tone_match import curve, tone_hist
    target = tone_hist(ref)
    small = img.resize((256, max(1, int(256 * img.height / img.width))))
    dist = lambda g: float(np.abs(tone_hist(curve(small, g)) - target).sum())
    best = float(min(np.arange(0.7, 1.81, 0.05), key=dist))
    info = {"gamma": round(best, 2), "tone_before": round(dist(1.0), 4), "tone_after": round(dist(best), 4)}
    return (img if abs(best - 1.0) < 1e-6 else curve(img, best)), info


def iou(a, b):
    ix = max(0, min(a[2], b[2]) - max(a[0], b[0])) * max(0, min(a[3], b[3]) - max(a[1], b[1]))
    return ix / max(area(a) + area(b) - ix, 1e-9)


def area(b):
    return (b[2] - b[0]) * (b[3] - b[1])


UNCOUNTABLE = ("city", "skyline", "desk", "wall", "window", "floor", "sky", "background", "building", "board")
EXPR = ("look", "smile", "eyes", "frown", "surprised", "worried", "angry", "sweat", "happy", "sad")


def restore(src: Path, cand: Path, regions, feather=0.015):
    """Paste the source back everywhere outside `regions` (0-1 boxes), feathered: the editor may only change the part
    of the panel the instruction is about (plan-loop-fixes.md fix 2/3, agreed with Codex review)."""
    from PIL import ImageFilter
    a, b = Image.open(src).convert("RGB"), Image.open(cand).convert("RGB")
    W, H = a.size
    m = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(m)
    for r in regions:
        d.rectangle((int(r[0] * W), int(r[1] * H), int(r[2] * W), int(r[3] * H)), fill=255)
    Image.composite(b, a, m.filter(ImageFilter.GaussianBlur(feather * max(W, H)))).save(cand)


def candidates(T: Tools, step: dict, src: Path, seeds, rnd: int, out: Path, chars, instr: str, do_restore=False,
               move_method="blend"):
    """Make one candidate per seed for this step; returns [(path, seconds)]."""
    who = step.get("who")
    res = []
    duo = len(chars) > 1
    src_boxes = T.boxes(src)[0] if (duo or who or step["kind"] in ("scale", "face")) else {}
    auto = move_method == "auto"
    move_method, why = route(move_method, T, src)
    lop = layer_op(instr, who) if move_method == "layers" and step["kind"] == "edit" else None
    if auto and lop not in (None, "remove"):
        lop = None  # auto: expressions / gestures stay on the blend path (layers 12/16 vs blend 13-15/16)
    # layout op on one character: duo panels always (cut-out / layer); single panels only on the layer route (a
    # single-panel zoom stays a camera crop). 2026-12-18 fix: single-character layered panels used to fall through to
    # the whole-panel outpaint while the log said "layers" (S5 screen: no manifest, no review hold).
    per_char = (step["kind"] in ("scale", "zoom", "move") and who in src_boxes
                and (duo or (move_method == "layers" and step["kind"] != "zoom")))
    op = (f"layer_{lop}" if lop else ("layer_move" if move_method == "layers" else move_method) if per_char
          else "panel_" + step["kind"])
    T.route_log = {"move_method": "auto" if auto else move_method, "routed": move_method, "layer_op": lop, "why": why,
                   "op": op}
    for sd in seeds:
        p = out / f"r{rnd}-{step['i']}-s{sd}.png"
        if lop == "remove" and sd != seeds[0]:
            continue  # deterministic: one candidate (Codex: reported separately from blend's stochastic candidates)
        if lop:
            dt = T.layer_edit(src, who, instr, lop, sd, p)
        elif per_char:
            f = step.get("factor", 1.0) if step["kind"] != "scale" else step["factor"] ** (1 + 0.15 * (rnd - 1))
            dx = 0.0 if step["kind"] != "move" else (-0.08 if step["side"] == "left" else 0.08) * (1 + 0.5 * (rnd - 1))
            sc = f if step["kind"] != "move" else 1.0
            if move_method == "layers":
                dt = T.layer_move(src, who, src_boxes, sc, dx, sd, p)
            elif move_method in ("remove-paste", "remove-matte"):
                dt = T.remove_paste(src, who, src_boxes, sc, dx, sd, p, matte=move_method == "remove-matte")
            else:
                dt = T.composite(src, who, src_boxes, sc, dx, sd, p)
        elif step["kind"] == "scale":
            src_box = src_boxes.get(who, {}).get("box")
            cx = ((src_box[0] + src_box[2]) / 2) if src_box else 0.5
            anchor = "b" + ("l" if cx < 0.4 else "r" if cx > 0.6 else "")
            dt = T.outpaint(src, step["factor"] ** (1 + 0.15 * (rnd - 1)), anchor, sd, p)
        elif step["kind"] == "move":
            dt = T.outpaint(src, 0.85, "b" + step["side"][0], sd, p)
        elif step["kind"] == "zoom" and who in src_boxes:
            t0 = time.time()
            crop_zoom(src, src_boxes[who]["box"], step["factor"] ** (1 + 0.5 * (rnd - 1)), p)
            dt = round(time.time() - t0, 2)
        elif step["kind"] == "zoom":
            dt = T.edit(src, f"Zoom in: show {NAME[who]} larger and closer to the viewer, filling more of the panel. "
                             "Keep the character's identity, pose, expression and the drawing style unchanged. No text.",
                        sd, p)
        elif step["kind"] == "face":
            dt = T.crop_turn(src, who, src_boxes, step["side"], sd, p, rnd, instr) if who in src_boxes else \
                T.redraw(src, chars, src_boxes, who, step["side"], sd, p, rnd)
        else:
            dt = T.edit(src, f"{with_detail(instr, getattr(T, 'expr_detail', False))}. Keep the characters' identity, the background and the graphite pencil style "
                             "unchanged. No text, no speech bubbles.", sd, p)
        if do_restore:
            reg = None
            if str(p) in T.seam_region:  # composite: old box + new box + margin
                reg = [T.seam_region[str(p)]]
            elif step["kind"] == "edit" and re.match(r"\s*(add|put|place)\b", instr.lower()) and \
                    (m := re.search(r"\b(?:on|onto|at|in|near|beside|next to)\s+(?:the\s+)?([a-z ]+?)\s*$", instr.lower())):
                b = T.judge.object_box(src, m.group(1))  # trial 4: "add a mug on the desk" erased the whiteboard
                if b:  # the new object sits on/around the place: allow some height above it
                    h = b[3] - b[1]
                    reg = [(max(0, b[0] - .04), max(0, b[1] - max(.25, h) - .04), min(1, b[2] + .04), min(1, b[3] + .04))]
            elif step["kind"] == "edit" and re.search(r"\b(remove|delete|take away)\b", instr.lower()):
                ob = [b for (img, o), b in T.obj_box.items() if img == str(src) and mentioned(o, instr.lower())]
                if not ob and (m := re.search(r"\b(?:remove|delete|take away)\s+(?:the\s+|a\s+|an\s+)?([a-z ]+?)"
                                              r"(?:\s+(?:from|on|in|off)\b.*)?\s*$", instr.lower())):
                    tb = T.judge.object_box(src, m.group(1))  # trial 5: inventory called the mug a "cup"
                    if tb:
                        ob = [tb]
                if ob:  # only the removed object's area may change (trial 3: laptop removal took the monitor)
                    b = ob[0]
                    T.target_box[str(p)] = b
                    reg = [(max(0, b[0] - .04), max(0, b[1] - .04), min(1, b[2] + .04), min(1, b[3] + .04))]
            elif step["kind"] == "edit" and who in src_boxes and any(w in instr.lower() for w in EXPR):
                # head box (smoke 4: the whole-body box let the editor erase the whiteboard behind the panda)
                b = src_boxes[who].get("head") or src_boxes[who]["box"]
                mg = .03 if src_boxes[who].get("head") else .04
                reg = [(max(0, b[0] - mg), max(0, b[1] - mg), min(1, b[2] + mg), min(1, b[3] + mg))]
            if reg:
                restore(src, p, reg)
                T.tone_log.setdefault(str(p), {})["restored"] = [[round(v, 3) for v in r] for r in reg]
        T.tone_log.setdefault(str(p), {})["route"] = dict(T.route_log)
        res.append((p, dt))
    return res


def check(T: Tools, step: dict, src_boxes: dict, cand: Path, instr: str, start: Path | None = None):
    who = step.get("who")
    b, s1 = T.boxes(cand)
    info = {"locate_s": s1, "boxes": {k: v["box"] for k, v in b.items()}}
    if step["kind"] in ("scale", "zoom"):
        if who not in b or who not in src_boxes:
            return False, {**info, "why": f"{who} not found"}
        ratio = area(b[who]["box"]) / max(area(src_boxes[who]["box"]), 1e-6)
        rel = ratio
        others = [c for c in src_boxes if c != who and c in b]
        if others:  # relative to the other character: shrinking the whole scene is not "make the panda smaller"
            o = others[0]
            rel = ratio / max(area(b[o]["box"]) / max(area(src_boxes[o]["box"]), 1e-6), 1e-6)
        ok = rel < 0.92 if step["kind"] == "scale" else rel > 1.08
        return ok, {**info, "area_ratio": round(ratio, 3), "relative_ratio": round(rel, 3)}
    if step["kind"] == "move":
        if who not in b or who not in src_boxes:
            return False, {**info, "why": f"{who} not found"}
        c0 = (src_boxes[who]["box"][0] + src_boxes[who]["box"][2]) / 2
        c1 = (b[who]["box"][0] + b[who]["box"][2]) / 2
        shift = c1 - c0
        rel = shift
        others = [c for c in src_boxes if c != who and c in b]
        if others:  # relative to the other character (a whole-scene pan is not "move the panda")
            o = others[0]
            rel = shift - ((b[o]["box"][0] + b[o]["box"][2]) / 2 - (src_boxes[o]["box"][0] + src_boxes[o]["box"][2]) / 2)
        return (rel < -0.04 if step["side"] == "left" else rel > 0.04), {**info, "x_shift": round(shift, 3),
                                                                         "relative_shift": round(rel, 3)}
    if step["kind"] == "face":
        q = f"Is {NAME[who]} facing toward the {step['side']} side of the image (the viewer's {step['side']})?"
    else:
        q = f"Does this image satisfy this request: \"{instr}\"?"
    r = T.judge.yesno(cand, q)
    if step["kind"] == "edit" and start is not None:  # trial 4: "look sleepy" passed on an already-sleepy dragon
        a, b2 = start, cand
        hb = (src_boxes.get(who) or {}).get("head") if who else None
        if hb and any(w in instr.lower() for w in EXPR):  # fixes-2b (8B calibration, Codex agreed): ask on head crops;
            a, b2 = crop_to(start, hb, 0.06), crop_to(cand, hb, 0.06)  # full panels said yes to the sleepy no-op
        c = T.judge.compare(a, b2, f"Image 2 is an edited version of image 1. The request was: \"{instr}\". "
                                   "Is that change clearly visible when you compare image 2 with image 1?")
        return r["answer"] and c["answer"], {**info, "question": q, "judge_raw": r["raw"], "visible_change": c["answer"],
                                             "visible_on": "head" if a is not start else "panel",
                                             "yesno_s": r["s"]}
    if step["kind"] == "face" and start is not None:  # trial 3: a no-op "turn" passed when the start already said yes
        c = T.judge.compare(start, cand, f"Compared with image 1, is {NAME[who]} in image 2 clearly turned more toward "
                                         f"the {step['side']} side of the image?")
        return r["answer"] and c["answer"], {**info, "question": q, "judge_raw": r["raw"], "turned_more": c["answer"],
                                             "yesno_s": r["s"]}
    return r["answer"], {**info, "question": q, "judge_raw": r["raw"], "yesno_s": r["s"]}


def sheet(paths, labels, out):
    T = 360
    ims = [Image.open(p).convert("RGB") for p in paths]
    h = int(T * ims[0].height / ims[0].width)
    s = Image.new("RGB", (T * len(ims), h + 36), "white")
    d = ImageDraw.Draw(s)
    for k, (im, lab) in enumerate(zip(ims, labels)):
        im.thumbnail((T - 6, h))
        s.paste(im, (k * T + 3, 36))
        d.text((k * T + 4, 2), lab[:58], fill="black")
        d.text((k * T + 4, 16), lab[58:116], fill="black")
    s.save(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", required=True)
    ap.add_argument("--instruct", action="append", required=True)
    ap.add_argument("--chars", action="append", required=True, choices=["panda", "dragon"])
    ap.add_argument("--candidates", type=int, default=3)
    ap.add_argument("--rounds", type=int, default=3)
    from judge import LOOP_JUDGE
    ap.add_argument("--judge", default=LOOP_JUDGE)  # 8B: catches over-edits/seams
    ap.add_argument("--out", required=True)
    ap.add_argument("--restore", action="store_true",
                    help="paste the start image back outside the instruction's region (composites, expression edits)")
    ap.add_argument("--layers", help="layers mode: Phase 1 manifest (*__layers.json); --start must be its __none.png")
    ap.add_argument("--layer-harmonize", default="none", choices=["none", "band"])
    ap.add_argument("--expr-detail", action="store_true", help="append EXPR_DETAIL feature text to editor prompts")
    ap.add_argument("--layer-edit-version", type=int, default=1, choices=[1, 2],
                    help="Phase 3 layer edits: 1 = v1 (whole-image tone), 2 = character-pixel tone + gesture keeps the face")
    ap.add_argument("--move-method", default="blend", choices=["blend", "remove-paste", "remove-matte", "layers", "auto"],
                    help="two-shot move/resize: cut+flat fill+panel blend (trial 4) or removal plate + paste + band blend")
    ap.add_argument("--independent", action="store_true",
                    help="every instruction starts from --start (pass-rate evaluation) instead of chaining")
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    log = open(out / "loop.jsonl", "a")
    T = Tools(a.judge)
    T.layers, T.layer_harmonize = (json.loads(Path(a.layers).read_text()) if a.layers else None), a.layer_harmonize
    T.layers_start = a.start
    T.layers_path = str(a.layers) if a.layers else None
    T.layer_edit_version = a.layer_edit_version
    T.expr_detail = a.expr_detail
    if a.move_method == "auto" and a.layer_harmonize != "none":  # band output is not a recomposite (Codex diff 2)
        raise SystemExit("--move-method auto needs --layer-harmonize none")
    if a.layers and a.move_method in ("layers", "auto"):  # the manifest must describe the start image exactly
        import numpy as np
        d0 = int(np.abs(np.asarray(recompose(T.layers)).astype(int) - np.asarray(Image.open(a.start).convert("RGB")).astype(int)).max())
        if d0:
            raise SystemExit(f"--layers manifest does not recompose to --start (max diff {d0})")
    if a.move_method == "layers" and not a.layers:
        raise SystemExit("--move-method layers needs --layers")
    print(f"[gen] load_s: {T.judge.load_s} judge={a.judge}", flush=True)
    cur = Path(a.start)
    start_boxes, _ = T.boxes(cur)
    base_flags, _ = T.flags(cur, a.chars)
    base_id = {c: T.identity(cur, c, start_boxes.get(c, {}).get("box")) for c in a.chars}
    base_objs = T.inventory(cur)
    print(f"[loop] start objects: {base_objs}", flush=True)
    log.write(json.dumps({"event": "start", "image": str(cur), "judge": a.judge, "move_method": a.move_method,
                          "layers": a.layers, "layer_harmonize": a.layer_harmonize, "flags": base_flags, "identity": base_id,
                          "boxes": {k: v["box"] for k, v in start_boxes.items()}}) + "\n")
    n = 0
    for si, instr in enumerate(a.instruct, 1):
        if a.independent:
            cur = Path(a.start)
        step = {**parse(instr, a.chars), "i": si}
        print(f"[loop] step {si}: '{instr}' -> {step}", flush=True)
        done = False
        pre = None
        if step["kind"] == "face":
            q = f"Is {NAME[step['who']]} facing toward the {step['side']} side of the image (the viewer's {step['side']})?"
            pre = T.judge.yesno(cur, q)["answer"]  # logged only: judge left/right on the start is unreliable (smoke 4)
            log.write(json.dumps({"event": "face_precheck", "step": si, "start_already": pre}) + "\n")
        elif step["kind"] == "edit":  # logged hint only (Codex 2026-12-15): "already sleepy" starts give no-op edits;
            pre = T.judge.yesno(cur, f"Does this image satisfy this request: \"{instr}\"?")["answer"]  # the
            log.write(json.dumps({"event": "edit_precheck", "step": si, "start_already": pre}) + "\n")  # head-crop
            # visible-change compare in check() is what rejects them (fixes-2b, 8B calibration)
        allc = []  # every candidate of this step (for the already_satisfied report)
        for rnd in range(1, a.rounds + 1):
            src_boxes, _ = T.boxes(cur)
            seeds = [100 * rnd + k for k in range(1, a.candidates + 1)]
            scored = []
            for p, gen_s in candidates(T, step, cur, seeds, rnd, out, a.chars, instr, a.restore,
                                          a.move_method):
                n += 1
                ok, info = check(T, step, src_boxes, p, instr, cur)
                fl, fl_s = T.flags(p, a.chars)
                b, _ = T.boxes(p)
                ids = {c: T.identity(p, c, b.get(c, {}).get("box")) for c in a.chars}
                new_flags = [f for f in fl if f not in base_flags]
                id_drop = max(base_id[c] - ids[c] for c in a.chars)
                g = T.guards(cur, p, instr, base_objs if a.independent or si == 1 else T.inventory(cur),
                             composite=len(a.chars) > 1 and step["kind"] in ("scale", "zoom", "move"),
                             turn=step["kind"] == "face", pose=(T.tone_log.get(str(p)) or {}).get("pose"),
                             box=src_boxes.get(step.get("who"), {}).get("box"))
                if step["kind"] in ("scale", "zoom", "move"):
                    g["other_change"] = False  # layout changes by design here; judged by objects/seam/identity
                if step["kind"] == "edit" and re.match(r"\s*(add|put|place)\b", instr.lower()):
                    g["other_change"] = False  # the 8B counts the requested addition as "another change" (trial 3)
                if step["kind"] == "zoom":
                    g["lost_objects"] = []  # a zoom crops things out by design (trial 3: books/desk false rejects)
                guard_fail = (g["other_change"] or bool(g["lost_objects"]) or g.get("seam", False) or g.get("bg_broken", False)
                              or bool(g.get("count_changed"))
                              or g.get("pose_lost", False) or g.get("gesture_kept") is False)
                # a turned head embeds differently: human-good turns ranged 0.007-0.139 (trials 3-4); bad turns were
                # caught by other guards, never by identity alone (fixes-2 calibration, Codex agreed)
                id_limit = 0.15 if step["kind"] == "face" else 0.05
                passed = ok and not new_flags and id_drop <= id_limit and not guard_fail
                tl = T.tone_log.get(str(p)) or {}
                exact = T.layer_exact(p) if tl.get("manifest") else None
                if exact:  # in-loop guard: a layer candidate that is not the recomposite of its manifest is rejected
                    passed = False
                # auto route: an exact layer removal bypasses the judge verdict (it cannot score removals: offline
                # re-score) but is only HELD for review, never accepted (Codex loop-route review 3)
                held_rm = a.move_method == "auto" and tl.get("op") == "remove" and exact == 0
                rec = {"event": "candidate", "step": si, "instruction": instr, "action": step, "round": rnd,
                       "layer_exact_max_diff": exact, "held_layer_removal": held_rm,
                       "image": str(p), "gen_s": gen_s, "check_ok": ok, "new_flags": new_flags, "flags_s": fl_s,
                       "identity": ids, "id_drop": round(id_drop, 4), "pass": passed, "tone": T.tone_log.get(str(p)),
                       **g, **info}
                log.write(json.dumps(rec) + "\n")
                log.flush()
                scored.append(rec)
                allc.append(rec)
                print(f"[gen] image {n} step={si} round={rnd} pass={passed} check={ok} new_flags={new_flags} "
                      f"id_drop={id_drop:.3f} guards={ {k: v for k, v in g.items() if k != 'guards_s'} } image_s: {gen_s}", flush=True)
            sheet([cur] + [r["image"] for r in scored],
                  ["START"] + [f"{'PASS' if r['pass'] else 'fail'} chk={r['check_ok']} flags={r['new_flags']} "
                               f"id-{r['id_drop']:.2f}" for r in scored], out / f"round-{rnd}-step-{si}.png")
            good = [r for r in scored if r["pass"]] or [r for r in scored if r.get("held_layer_removal")]
            if good:
                best = max(good, key=lambda r: -r["id_drop"])  # ranking: identity kept best (all passes met the check)
                cur = Path(best["image"])
                if not a.independent:  # chained: later steps are judged against the image they start from
                    nb, _ = T.boxes(cur)
                    base_flags, _ = T.flags(cur, a.chars)
                    base_id = {c: T.identity(cur, c, nb.get(c, {}).get("box")) for c in a.chars}
                # two-shot moves: the editor redraws what was behind the character (frame stubs, doubled laptop) and
                # no judge question or pixel metric caught it in trials 3-4 / smokes 6-7 -> always flag for a human
                review = len(a.chars) > 1 and step["kind"] == "move"
                layer_op_ = (best.get("tone") or {}).get("manifest") and a.move_method == "auto"
                if layer_op_:  # auto route: every layer op (move/scale/zoom/removal) is held; no unattended continuation.
                    review = True  # A chained run therefore always stops here, so T.layers never needs to advance within
                    # a run (Codex diff review 1): continuation = new run from held-for-review.png + its __layers.json
                log.write(json.dumps({"event": "accept", "step": si, "round": rnd, "image": str(cur),
                                      "needs_review": review, "accept_rule": "layer-removal-exact (held)"
                                      if best.get("held_layer_removal") else "judge"}) + "\n")
                if review:
                    print(f"[loop] step {si}: {'layer op' if layer_op_ else 'two-shot move'} HELD for human review "
                          f"({best['image']})", flush=True)
                    if not a.independent:  # gate (Codex review): later steps must not build on an unreviewed move
                        held = out / "held-for-review.png"
                        Image.open(cur).save(held)
                        mp = cur.with_name(cur.stem + "__layers.json")
                        if mp.exists():  # continuation after review: --start held-for-review.png --layers this
                            (out / "held-for-review__layers.json").write_text(mp.read_text())
                        log.write(json.dumps({"event": "held_for_review", "step": si, "image": str(cur)}) + "\n")
                        print(f"[loop] stopping the chain; review {held}, then rerun from it with the remaining "
                              "instructions", flush=True)
                        Image.open(cur).save(out / "final.png")
                        return
                print(f"[loop] step {si} accepted {cur.name} in round {rnd}", flush=True)
                done = True
                break
        if not done:
            log.write(json.dumps({"event": "give_up", "step": si, "rounds": a.rounds,
                                  # reporting only (Codex: a hint, not a stop rule): the judge thought the start
                                  # already satisfied the request and no candidate showed a visible change
                                  "already_satisfied": bool(pre and step["kind"] == "edit" and allc and
                                                            all(r.get("visible_change") is False for r in allc))})
                      + "\n")  # Codex 2026-12-15: only if NO candidate showed a visible change
            print(f"[loop] step {si} not satisfied after {a.rounds} rounds; keeping previous image", flush=True)
    Image.open(cur).save(out / "final.png")
    log.write(json.dumps({"event": "final", "image": str(cur)}) + "\n")
    print(f"[loop] final {cur}", flush=True)


if __name__ == "__main__":
    main()
