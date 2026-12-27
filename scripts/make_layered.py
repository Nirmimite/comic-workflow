#!/usr/bin/env python
"""Layered production panels (notes/plan-layered-production.md + Codex revision). Opt-in orchestrator; make_panel.py
and layers_phase1.py are unchanged and run as subprocesses (one model in memory at a time, each step through run.py).

  make_layered.py SPEC.yaml --out D [--only ID] [--steps target,green,pick,plates,compose,check,sheet]
  make_layered.py calibrate --out D        # pick rules on the labelled P3/S2 green seeds (all labelled usable)

Per panel (D/<id>/): target/ (flat target + control seed, make_panel), green/ (4B + A5 green-key layers, 4 seeds,
mattes/), pick.json (per-seed metrics, the pick or "not layerable"), scene.yaml (layers_phase1 scene config),
layers/ (FLUX 3 plates, background-tone compose, blind sheet), <id>.png + <id>__layers.json (the picked composite and
its manifest, recomposes exactly), layered.jsonl (every decision).

Pick rules (fail closed: an error or missing value fails the seed):
  matte    alpha>0.5 components (8-conn): dominant >= 95% of alpha area, no foreground = fail; residual green
           (Lab 128-a* > 6) in the figure's interior (alpha eroded 7 px) < 0.5%; alpha bbox clear of the
           left/right/top edge (2 px)
  identity eval/score.id_scores margin (own refs - other character's refs) of the layer on paper > 0
  facing   DINO: the layer is more similar to the target's crop of that character than its mirror image is
  v1 rules (residue on the full alpha, identity >= p10 of published close-up crops, judge yes/no facing) rejected
  all 16 labelled-usable P3/S2 seeds in calibration (runs/layers/prod/calibrate): soft edges are green-tinted,
  full figures score lower than close-up crops, and the judge called the right-facing S2 dragon left-facing.
  v2 passes 15/16 (the reject, P3 dragon s3, has its horn tips cut by the top edge: a correct reject); calibrated
  on positives only, so false accepts are untested until the new panels.
  v3 (notes/plan-layered-pick-v3.md, after the 6-panel validation): residue on the keyed source is diagnostic only
  (despill removes it; it made S4/S11 not layerable); gate = visible green on the composited layer < 0.1%.
  Facing: per character n_neg/n_pos = seeds with DINO margin < -0.01 / > +0.01; flip all (mirror files) iff
  n_neg >= 3 and n_pos == 0, else a seed with margin < -0.01 fails. Canon questions (judge, strict yes/no) are
  logged for every seed; only those in CANON_GATES gate (set from runs/layers/prod/canon-calibration.jsonl).
  pose/expression/props/cut-off torso: NOT checked automatically -> pick sheet is a mandatory human review
Plates: lowest seed with no duplicated layer prop (judge counts from compose); tone guard logged only.
"""
import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import yaml
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
from cast import CAST  # noqa: E402
from paths import PY  # noqa: E402
sys.path.insert(0, str(ROOT / "scripts"))
GREEN = ("Isolated alone on a flat solid bright green (#00ff00) chroma-key background, no floor, no wall, no scenery")
PLATE_TAIL = " No characters, no people, no animals. No text, no speech bubbles."
PAPER = (236, 231, 220)
STEPS = ["target", "green", "pick", "plates", "compose", "check", "sheet"]
CANON_Q = CAST.canon_questions  # per-layer canon questions (casts/<cast>/cast.yaml)
CANON_GATES = CAST.canon_gates  # calibration 2026-12-18 (plan v3); the others are logged only
SUPPORT_RE = r"\b(lean|leans|leaning|sit|sits|sitting|seated|resting|rests on|rest on|kneel|kneeling|perch|perched)\b"
FACE_EPS = 0.01


def rel(p):
    return str(Path(p).resolve().relative_to(ROOT))


def log(d: Path, rec):
    rec["t"] = time.strftime("%H:%M:%S")
    with open(d / "layered.jsonl", "a") as f:
        f.write(json.dumps(rec) + "\n")
    print("[layered] " + json.dumps(rec)[:400], flush=True)


def run(name, note, cmd):
    full = [PY, "scripts/run.py", "--project", "dpvd-loop", "--group", "layers-prod", "--name", name, "--note", note,
            "--", *cmd]
    r = subprocess.run(full, cwd=ROOT)
    if r.returncode:
        raise SystemExit(f"step {name} failed (exit {r.returncode})")


# ---------------- pick metrics ----------------
def matte_checks(layer: Image.Image):
    import cv2
    a = np.asarray(layer.getchannel("A")).astype(np.float32) / 255
    fg = (a > 0.5).astype(np.uint8)
    if not fg.any():
        return {"ok": False, "why": "no foreground"}
    n, cc, st, _ = cv2.connectedComponentsWithStats(fg, connectivity=8)
    areas = sorted((int(st[i, cv2.CC_STAT_AREA]) for i in range(1, n)), reverse=True)
    dom = areas[0] / max(sum(areas), 1)
    lab = cv2.cvtColor(np.asarray(layer.convert("RGB")), cv2.COLOR_RGB2LAB).astype(np.float32)
    # the despilled layer is grey, so residue is measured on the ORIGINAL green-key image by the caller (src_rgb)
    ys, xs = np.nonzero(fg)
    H, W = fg.shape
    edge = {"left": int(xs.min()) <= 2, "right": int(xs.max()) >= W - 3, "top": int(ys.min()) <= 2}
    return {"ok": None, "dominant_frac": round(dom, 4), "components": len(areas), "edge": edge, "lab_unused": lab.shape[2]}


def green_residue(src: Image.Image, layer: Image.Image):
    """share of INTERIOR foreground pixels (alpha > 0.5, eroded 7 px: soft edges are green-tinted by nature) whose
    ORIGINAL colour is still green (128 - a* > 6): key bleeding into the character that despill would hide."""
    import cv2
    a = cv2.erode((np.asarray(layer.getchannel("A")) > 127).astype(np.uint8), np.ones((7, 7), np.uint8)) > 0
    lab = cv2.cvtColor(np.asarray(src.convert("RGB")), cv2.COLOR_RGB2LAB).astype(np.float32)
    g = (128.0 - lab[..., 1]) > 6
    return float((g & a).sum() / max(a.sum(), 1))


def visible_green(layer: Image.Image):
    """share of the COMPOSITED layer's interior (alpha > 127, eroded 7 px) that is visibly green (Lab 128-a* > 6)."""
    import cv2
    a = cv2.erode((np.asarray(layer.getchannel("A")) > 127).astype(np.uint8), np.ones((7, 7), np.uint8)) > 0
    lab = cv2.cvtColor(np.asarray(layer.convert("RGB")), cv2.COLOR_RGB2LAB).astype(np.float32)
    return float((((128.0 - lab[..., 1]) > 6) & a).sum() / max(a.sum(), 1))


def strict_yesno(J, img, q):
    raw = J.ask(img, q + "\nAnswer with one word: yes or no.", max_tokens=8)[0].strip()
    t = raw.lower()
    return (True if t.startswith("yes") else False if t.startswith("no") else None), raw[:40]


def on_paper(layer: Image.Image):
    bg = Image.new("RGB", layer.size, PAPER)
    bg.paste(layer, (0, 0), layer)
    bb = layer.getchannel("A").getbbox()
    return bg.crop(bb) if bb else bg


def facing_dino(layer_img: Image.Image, target_crop: Image.Image):
    """True when the layer is more similar (DINO cosine) to the target crop than its mirror image is."""
    from PIL import ImageOps
    from score import embed
    et = embed(target_crop)
    same, mirror = float(embed(layer_img) @ et), float(embed(ImageOps.mirror(layer_img)) @ et)
    return {"sim_same": round(same, 4), "sim_mirror": round(mirror, 4), "ok": same > mirror}


def pick_layer(J, target: Path, tgt_chars, who, seeds_layers, d: Path, facing_gate=True):
    """seeds_layers: [(seed, green_src_path, layer_path)] -> (picked layer path or None, per-seed rows).
    facing_gate=False (panels with `anchor: bbox`): the flat target's layout may be the failure being fixed, so the
    DINO facing margin against its crop is logged only (no flip, no gate) and a target the judge cannot read is allowed."""
    sys.path.insert(0, str(ROOT / "eval"))
    from score import id_scores
    timg = Image.open(target).convert("RGB")
    tc = next((c for c in tgt_chars if c["label"] == who), None)
    if tc is not None and not tc.get("box") and not facing_gate:  # anchor: a box-less answer only disables the diagnostic
        tc = None
    rows = []
    t_face = None
    if tc is not None:
        try:
            b = tc["box"]
            W, H = timg.size
            pad = 0.02
            crop = timg.crop((int(max(0, b[0] - pad) * W), int(max(0, b[1] - pad) * H), int(min(1, b[2] + pad) * W),
                              int(min(1, b[3] + pad) * H)))
            cp = d / f"target-crop-{who}.png"
            crop.save(cp)
            t_face = crop
        except Exception as e:  # a malformed judge box: fatal with the facing gate, a skipped diagnostic without it
            if facing_gate:
                raise
            log(d, {"event": "target_crop_failed", "char": who, "box": tc.get("box"), "error": repr(e)[:200]})
    thr = {"rule": "v3", "face_eps": FACE_EPS, "canon_gates": sorted(CANON_GATES)}
    from PIL import ImageOps
    rows = []
    for seed, src, lp in seeds_layers:  # pass 1: metrics on the generated orientation
        row = {"char": who, "seed": seed, "layer": rel(lp)}
        try:
            L = Image.open(lp).convert("RGBA")
            row["matte"] = matte_checks(L)
            row["green_residue_src"] = round(green_residue(Image.open(src), L), 5)  # diagnostic (v3)
            row["visible_green"] = round(visible_green(L), 5)
            fp = d / f"layer-{who}-s{seed}-on-paper.png"
            on_paper(L).save(fp)
            row["identity"] = id_scores(Image.open(fp).convert("RGB"), who)
            if t_face is None and facing_gate:
                raise ValueError(f"judge did not locate {who} in the target")
            if t_face is not None:
                try:
                    row["facing"] = facing_dino(Image.open(fp).convert("RGB"), t_face)
                    row["facing"]["margin"] = round(row["facing"]["sim_same"] - row["facing"]["sim_mirror"], 4)
                except Exception as e:  # diagnostic only without the facing gate
                    if facing_gate:
                        raise
                    row["facing_error"] = repr(e)[:200]
        except Exception as e:  # fail closed
            row["error"] = repr(e)[:200]
        rows.append(row)
    ms = [r["facing"]["margin"] for r in rows if "facing" in r]
    n_neg, n_pos = sum(m < -FACE_EPS for m in ms), sum(m > FACE_EPS for m in ms)
    flip = facing_gate and n_neg >= 3 and n_pos == 0
    orient = {"n_neg": n_neg, "n_pos": n_pos, "flip": flip, "facing_gate": facing_gate}
    log(d, {"event": "orientation", "char": who, **orient})
    pick = None
    for (seed, src, lp), row in zip(seeds_layers, rows):
        try:
            if "error" in row:
                raise RuntimeError(row["error"])
            mc, m = row["matte"], (row["facing"]["margin"] if "facing" in row else None)
            use = Path(lp)
            fp = d / f"layer-{who}-s{seed}-on-paper.png"
            if flip:
                use = Path(lp).with_name(Path(lp).stem + "__mirror.png")
                ImageOps.mirror(Image.open(lp).convert("RGBA")).save(use)
                fp = d / f"layer-{who}-s{seed}-on-paper__mirror.png"
                ImageOps.mirror(Image.open(d / f"layer-{who}-s{seed}-on-paper.png")).save(fp)
                m = -m
            row["use"], row["mirrored"], row["margin_used"] = rel(use), flip, m
            canon = {}
            for k, (applies, q, exp) in CANON_Q.items():
                if applies in (who, "both"):
                    ans, raw = strict_yesno(J, fp, q)
                    canon[k] = {"answer": ans, "raw": raw, "expected": exp, "ok": ans is exp}
            row["canon"] = canon
            ok_matte = (mc.get("dominant_frac", 0) >= 0.95 and row["visible_green"] < 0.001
                        and not any(mc.get("edge", {}).values()) and mc.get("why") is None)
            ok_id = row["identity"]["id_margin"] > 0
            ok_face = (m >= -FACE_EPS) if facing_gate else True
            ok_canon = all(canon[k]["ok"] for k in CANON_GATES if k in canon)
            row["pass"] = {"matte": ok_matte, "identity": ok_id, "facing": ok_face, "canon": ok_canon}
            row["ok"] = ok_matte and ok_id and ok_face and ok_canon
        except Exception as e:  # fail closed
            row["error"] = repr(e)[:200]
            row["ok"] = False
        log(d, {"event": "layer_seed", **row})
        if row["ok"] and pick is None:
            pick = ROOT / row["use"]
    thr["orientation"] = orient
    return pick, rows, thr


# ---------------- steps ----------------
def specs(path):
    s = yaml.safe_load(Path(path).read_text())
    return s, s["panels"]


def step_target(p, d):
    y = {"size": p["size"], "seeds": [p["target_seed"], p["control_seed"]],
         "panels": [{k: p[k] for k in ("id", "chars", "text", "refs", "bbox") if k in p}]}
    (d / "target.yaml").write_text(yaml.safe_dump(y, sort_keys=False, allow_unicode=True))
    run(f"lp-{p['id']}-target", "layered production: flat target + control seed",
        [PY, "scripts/make_panel.py", str(d / "target.yaml"), "--out", str(d / "target")])


def step_green(p, d, seeds):
    panels = [{"id": f"{p['id']}-{who}-green", "chars": [who], "refs": L.get("refs", p.get("refs", [])),
               "text": L["pose"].rstrip(". ") + ". " + GREEN} for who, L in p["layers"].items()]
    y = {"size": [1024, 1024], "seeds": seeds, "panels": panels}
    (d / "green.yaml").write_text(yaml.safe_dump(y, sort_keys=False, allow_unicode=True))
    run(f"lp-{p['id']}-green", "layered production: green-key character layers",
        [PY, "scripts/make_panel.py", str(d / "green.yaml"), "--out", str(d / "green")])
    run(f"lp-{p['id']}-matte", "layered production: chroma mattes",
        [PY, "scripts/layers.py", "matte", str(d / "green"), "--chroma"])


def target_path(p, d, seed=None):
    return d / "target" / f"{p['id']}__s{seed or p['target_seed']}.png"


def step_pick(p, d, seeds, J):
    target = target_path(p, d)
    try:
        loc = J.locate(target)
    except Exception as e:  # anchor: bbox panels place by box; the target crop only feeds a diagnostic
        if p.get("anchor") != "bbox":
            raise
        loc = {"chars": [], "error": repr(e)[:200]}
    log(d, {"event": "locate_target", "image": rel(target), **{k: v for k, v in loc.items() if k in ("chars", "error")}})
    out = {"target": rel(target), "layers": {}, "rows": {}, "thresholds": {}}
    for who in p["layers"]:
        sl = [(s, d / "green" / f"{p['id']}-{who}-green__s{s}.png",
               d / "green" / "mattes" / f"{p['id']}-{who}-green__s{s}__layer.png") for s in seeds]
        pick, rows, thr = pick_layer(J, target, loc.get("chars", []), who, sl, d, facing_gate=p.get("anchor") != "bbox")
        out["layers"][who] = rel(pick) if pick else None
        out["rows"][who], out["thresholds"][who] = rows, thr
    out["layerable"] = all(out["layers"].values())
    out["needs_review"] = {"pick_sheet": "mandatory (pose, expression, props, cut-off torso are not auto-checked)",
                           "mirrored": [w for w, t in out["thresholds"].items() if t.get("orientation", {}).get("flip")]}
    (d / "pick.json").write_text(json.dumps(out, indent=2))
    log(d, {"event": "pick", "layers": out["layers"], "layerable": out["layerable"]})
    if out["layerable"]:
        scene = {"target": rel(target), "controls": [rel(target_path(p, d, p["control_seed"]))],
                 "layers": out["layers"], "z": {w: L["z"] for w, L in p["layers"].items()},
                 "props": {w: L.get("props", []) for w, L in p["layers"].items()},
                 "bg_ref_box": p.get("bg_ref_box", [0, 0, 1, 0.2]), "size": p["size"],
                 "scene": p["plate"].rstrip(". ") + "." + PLATE_TAIL, "fit_bottom": p.get("anchor") != "bbox",
                 "plate_require": p.get("plate_require", [])}
        if p.get("anchor") == "bbox":  # spec bbox [top, left, bottom, right] on 0-1000 -> [x0, y0, x1, y1] fractions
            boxes = {b["id"]: b["bbox"] for b in p["bbox"]}
            boxes.update({w: L["box"] for w, L in p["layers"].items() if "box" in L})  # per-layer layout override
            scene["align"] = {w: L["align"] for w, L in p["layers"].items() if "align" in L}
            scene["anchor_boxes"] = {w: [v[1] / 1000, v[0] / 1000, v[3] / 1000, v[2] / 1000] for w, v in boxes.items()}
        (d / "scene.yaml").write_text(yaml.safe_dump(scene, sort_keys=False, allow_unicode=True))
    pick_sheet(p, d, out)
    return out


def pick_sheet(p, d, out):
    """target crop of each character next to every seed's layer, pass/fail per rule: the human pose/expression gate."""
    tiles = []
    for who, rows in out["rows"].items():
        cp = d / f"target-crop-{who}.png"
        row = [(f"TARGET {who}", Image.open(cp).convert("RGB") if cp.exists() else Image.new("RGB", (10, 10), "white"))]
        for r in rows:
            fp = d / f"layer-{who}-s{r['seed']}-on-paper{'__mirror' if r.get('mirrored') else ''}.png"
            lab = f"s{r['seed']} {'PICK' if out['layers'][who] == r.get('use', r['layer']) else ''}" + \
                  f"{' MIRRORED' if r.get('mirrored') else ''} " + \
                  (" ".join(f"{k}:{'y' if v else 'n'}" for k, v in r.get("pass", {}).items()) or r.get("error", "")[:30])
            row.append((lab, Image.open(fp).convert("RGB") if fp.exists() else Image.new("RGB", (10, 10), "white")))
        tiles.append(row)
    th = 300
    rows_img = []
    for row in tiles:
        ims = [(lab, im.resize((max(1, int(im.width * th / im.height)), th))) for lab, im in row]
        w = sum(im.width + 8 for _, im in ims)
        r = Image.new("RGB", (w, th + 22), "white")
        dr, x = ImageDraw.Draw(r), 0
        for lab, im in ims:
            r.paste(im, (x, 22))
            dr.text((x + 2, 4), lab, fill="black")
            x += im.width + 8
        rows_img.append(r)
    sh = Image.new("RGB", (max(r.width for r in rows_img), sum(r.height for r in rows_img)), "white")
    y = 0
    for r in rows_img:
        sh.paste(r, (0, y))
        y += r.height
    sh.save(d / "pick-sheet.png")


def step_plates(p, d):
    run(f"lp-{p['id']}-plates", "layered production: FLUX.2 klein 4B plates (FLUX 3 retired 2026-12-25)",
        [PY, "scripts/layers_phase1.py", "plates4b", "--scene", str(d / "scene.yaml"), "--out", str(d / "layers")])


def step_compose(p, d):
    run(f"lp-{p['id']}-compose", "layered production: compose, background-only plate tone",
        [PY, "scripts/layers_phase1.py", "compose", "--scene", str(d / "scene.yaml"), "--tone", "bg",
         "--out", str(d / "layers")])
    ev = [json.loads(x) for x in open(d / "layers" / "phase1.jsonl")]
    props = {Path(e["image"]).name: e for e in ev if e.get("event") == "plate_props"}
    need = {x for L in p["layers"].values() for x in L.get("props", [])} | {"person", *CAST.ids}
    plates = sorted(x.name for x in (d / "layers" / "plates").glob("plate-*.png"))
    chosen = None
    for name in plates:
        e = props.get(name)
        counts = e.get("counts") if e else None
        complete = isinstance(counts, dict) and need <= set(counts) and all(isinstance(counts[k], int) for k in need)
        req = p.get("plate_require", [])
        has = isinstance(counts, dict) and all(isinstance(counts.get(k), int) and counts[k] >= 1 for k in req)
        ok = complete and not any(counts[k] for k in need) and has  # fail closed: missing/malformed counts fail
        log(d, {"event": "plate_seed", "plate": name, "counts": counts, "complete": complete, "required": req,
                "has_required": has, "ok": ok})
        if ok and chosen is None:
            chosen = name
    if chosen is None:
        raise RuntimeError("no plate without duplicated layer props / complete judge counts")
    stem = Path(chosen).stem
    comp = d / "layers" / "compose" / f"{stem}__none.png"
    man = d / "layers" / "compose" / f"{stem}__layers.json"
    for f in (comp, man):
        if not f.exists():
            raise RuntimeError(f"compose output missing: {rel(f)}")
    (d / f"{p['id']}.png").write_bytes(comp.read_bytes())
    (d / f"{p['id']}__layers.json").write_bytes(man.read_bytes())
    log(d, {"event": "plate_pick", "plate": chosen, "composite": rel(comp), "manifest": rel(man)})


def step_check(p, d):
    from iterate import recompose
    res = {}
    for man in sorted((d / "layers" / "compose").glob("*__layers.json")) + [d / f"{p['id']}__layers.json"]:
        if not man.exists():
            continue
        comp = man.with_name(man.name.replace("__layers.json", "__none.png" if "compose" in str(man.parent) else ".png"))
        a = np.asarray(recompose(json.loads(man.read_text()))).astype(int)
        b = np.asarray(Image.open(comp).convert("RGB")).astype(int)
        res[rel(man)] = int(np.abs(a - b).max()) if a.shape == b.shape else f"shape {a.shape} vs {b.shape}"
    log(d, {"event": "exactness", "max_diff": res})
    bad = {k: v for k, v in res.items() if v != 0}
    if bad:
        raise SystemExit(f"manifest does not recompose exactly: {bad}")


def step_sheet(p, d):
    run(f"lp-{p['id']}-sheet", "layered production: blind sheet",
        [PY, "scripts/layers_phase1.py", "sheet", "--scene", str(d / "scene.yaml"), "--out", str(d / "layers")])


def preflight(p, seeds):
    """fail before any model runs: required fields, refs exist, bbox [top, left, bottom, right] on 0-1000."""
    for k in ("id", "chars", "size", "target_seed", "control_seed", "text", "plate", "layers"):
        if k not in p:
            raise SystemExit(f"{p.get('id')}: missing {k}")
    if set(p["layers"]) != set(p["chars"]):
        raise SystemExit(f"{p['id']}: layers must name exactly the chars")
    for r in p.get("refs", []) + [r for L in p["layers"].values() for r in L.get("refs", [])]:
        if not (CAST.refs_dir / f"{r}.png").exists():
            raise SystemExit(f"{p['id']}: ref {r} not in {CAST.refs_dir}")
    for b in p.get("bbox", []) + [{"id": w, "bbox": L["box"]} for w, L in p["layers"].items() if "box" in L]:
        t, l, bo, r = b["bbox"]
        if not (0 <= t < bo <= 1000 and 0 <= l < r <= 1000) or b["id"] not in p["chars"]:
            raise SystemExit(f"{p['id']}: bad bbox {b}")
    if p.get("anchor") not in (None, "bbox"):
        raise SystemExit(f"{p['id']}: anchor must be bbox or absent")
    if p.get("anchor") == "bbox" and sorted(b["id"] for b in p.get("bbox", [])) != sorted(p["chars"]):
        raise SystemExit(f"{p['id']}: anchor: bbox needs one bbox per character")
    import re
    for w, L in p["layers"].items():
        if "pose" not in L or "z" not in L:
            raise SystemExit(f"{p['id']}: layer {w} needs pose and z")
        if re.search(SUPPORT_RE, L["pose"].lower()):  # v3 rule 5: what the pose rests on must exist somewhere
            sup = L.get("support")
            if not sup:
                raise SystemExit(f"{p['id']}: layer {w} pose rests on something; add support: <surface>")
            if sup not in L.get("props", []) and sup not in p.get("plate_props", []):
                raise SystemExit(f"{p['id']}: support '{sup}' of {w} is in neither its props nor plate_props")


def calibrate(out: Path):
    from judge import LOOP_JUDGE, Judge
    J = Judge(LOOP_JUDGE)
    cases = [("p3", ROOT / "runs/007-finish-v3/tone/007-p3-duo-new-paradigm__s1__op-s1__op-s1__tone.png",
              ROOT / "runs/20261215-131943-phase0-green/out", "l0-{w}-green"),
             ("s2", ROOT / "runs/20261216-075006-s2-target/out/s2-duo-wall-screen__s1.png",
              ROOT / "runs/20261216-075459-s2-phase0-green/out", "s2-{w}-green")]
    summary = {}
    for sc, target, gdir, pat in cases:
        d = out / sc
        d.mkdir(parents=True, exist_ok=True)
        loc = J.locate(target)
        for w in CAST.ids:
            sl = [(s, gdir / f"{pat.format(w=w)}__s{s}.png", gdir / "mattes" / f"{pat.format(w=w)}__s{s}__layer.png")
                  for s in (1, 2, 3, 4)]
            pick, rows, thr = pick_layer(J, target, loc.get("chars", []), w, sl, d)
            summary[f"{sc}-{w}"] = {"pick": rel(pick) if pick else None, "thr": thr,
                                    "pass": [(r["seed"], r.get("pass"), r.get("error")) for r in rows]}
    (out / "calibration.json").write_text(json.dumps(summary, indent=2))
    print(json.dumps(summary, indent=1))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("spec", help="panel spec YAML, or 'calibrate'")
    ap.add_argument("--out", required=True)
    ap.add_argument("--only")
    ap.add_argument("--steps", default=",".join(STEPS))
    a = ap.parse_args()
    out = (ROOT / a.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    if a.spec == "calibrate":
        return calibrate(out)
    s, panels = specs(a.spec)
    seeds = s.get("layer_seeds", [1, 2, 3, 4])
    steps = a.steps.split(",")
    panels = [p for p in panels if not a.only or p["id"] == a.only]
    for p in panels:
        preflight(p, seeds)
    status = {}
    for p in panels:
        d = out / p["id"]
        d.mkdir(exist_ok=True)
        try:
            status[p["id"]] = panel(p, d, seeds, steps)
        except (SystemExit, Exception) as e:  # one panel failing is reported, the others still run
            status[p["id"]] = f"failed: {e!r}"[:300]
            log(d, {"event": "panel_failed", "error": status[p["id"]]})
    (out / "status.json").write_text(json.dumps(status, indent=2))
    print(json.dumps(status, indent=2))
    if any(not (v == "layered" or v.startswith("partial")) for v in status.values()):
        sys.exit(3)


def panel(p, d, seeds, steps):
    if True:
        if "target" in steps:
            step_target(p, d)
        if "green" in steps:
            step_green(p, d, seeds)
        if "pick" in steps:
            from judge import LOOP_JUDGE, Judge
            o = step_pick(p, d, seeds, Judge(LOOP_JUDGE))
            if not o["layerable"]:
                log(d, {"event": "not_layerable", "keep": rel(target_path(p, d))})
                return "not layerable (flat target kept)"
        later = {"plates", "compose", "check", "sheet"} & set(steps)
        if not later:
            return "partial: " + ",".join(steps)
        if not (d / "scene.yaml").exists():
            raise RuntimeError("no scene.yaml (pick step not run or not layerable)")
        if "plates" in steps:
            step_plates(p, d)
        if "compose" in steps:
            step_compose(p, d)
        if "check" in steps:
            step_check(p, d)
        if "sheet" in steps:
            step_sheet(p, d)
        if "compose" not in steps and not (d / f"{p['id']}.png").exists():
            return "partial: " + ",".join(steps)
        for f in (d / f"{p['id']}.png", d / f"{p['id']}__layers.json"):
            if not f.exists():
                raise RuntimeError(f"missing output {rel(f)}")
        return "layered"


if __name__ == "__main__":
    main()
