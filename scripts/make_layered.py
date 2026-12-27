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
STEPS = ["reuse", "target", "green", "props", "pick", "plates", "compose", "check", "sheet"]
BASELINE = ROOT / "notes/figures/layered-staging-baseline.json"  # pinned v1 inputs (notes/plan-layered-staging.md S1)
STAGING_KEYS = ("reuse_from", "props", "contact", "height_ratio", "plate_forbid", "share_layers")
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


def staging_panel(p):
    return any(k in p for k in STAGING_KEYS)


def sha256(path):
    import hashlib
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def step_reuse(p, d):
    """Copy the pinned v1 target, control and reused character layers (source + matte) into this panel and check every
    sha256 against the baseline (notes/plan-layered-staging.md R1/S1). Any mismatch stops the panel."""
    if "reuse_from" not in p:
        return
    cell = json.loads(BASELINE.read_text())["cells"][p["id"]]
    if cell["reuse_from"] != p["reuse_from"]:
        raise SystemExit(f"{p['id']}: reuse_from {p['reuse_from']} is not the pinned {cell['reuse_from']}")
    want = ["target", "control"] + [f"{k}:{w}" for w in p.get("reuse_layers", []) for k in ("source", "matte")]
    copied = {}
    for k in want:
        f = cell["files"][k]
        src = ROOT / f["path"]
        if sha256(src) != f["sha256"]:
            raise SystemExit(f"{p['id']}: pinned {k} {f['path']} changed")
        sub = {"target": "target", "control": "target"}.get(k.split(":")[0], "green/mattes" if k.startswith("matte") else "green")
        dst = d / sub / src.name
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(src.read_bytes())
        if sha256(dst) != f["sha256"]:
            raise SystemExit(f"{p['id']}: copy of {k} differs")
        copied[k] = rel(dst)
    log(d, {"event": "reuse", "from": p["reuse_from"], "copied": copied})


def verify_reuse(p, d):
    """Resume check (Codex code review): the copied pinned files still match the baseline."""
    if "reuse_from" not in p:
        return
    cell = json.loads(BASELINE.read_text())["cells"][p["id"]]
    for k in ["target", "control"] + [f"{x}:{w}" for w in p.get("reuse_layers", []) for x in ("source", "matte")]:
        f = cell["files"][k]
        sub = "target" if k in ("target", "control") else ("green/mattes" if k.startswith("matte") else "green")
        if sha256(d / sub / Path(f["path"]).name) != f["sha256"]:
            raise SystemExit(f"{p['id']}: {k} in {rel(d)} no longer matches the pinned baseline")


def step_target(p, d):
    if "reuse_from" in p:  # the pinned v1 target and control were copied by the reuse step
        return
    y = {"size": p["size"], "seeds": [p["target_seed"], p["control_seed"]],
         "panels": [{k: p[k] for k in ("id", "chars", "text", "refs", "bbox") if k in p}]}
    (d / "target.yaml").write_text(yaml.safe_dump(y, sort_keys=False, allow_unicode=True))
    run(f"lp-{p['id']}-target", "layered production: flat target + control seed",
        [PY, "scripts/make_panel.py", str(d / "target.yaml"), "--out", str(d / "target")])


def step_green(p, d, seeds):
    panels = [{"id": f"{p['id']}-{who}-green", "chars": [who], "refs": L.get("refs", p.get("refs", [])),
               "text": L["pose"].rstrip(". ") + ". " + GREEN} for who, L in p["layers"].items()
              if who not in p.get("reuse_layers", []) and who not in p.get("share_layers", {})]  # copied, not drawn
    if not panels:
        return
    y = {"size": [1024, 1024], "seeds": seeds, "panels": panels}
    (d / "green.yaml").write_text(yaml.safe_dump(y, sort_keys=False, allow_unicode=True))
    run(f"lp-{p['id']}-green", "layered production: green-key character layers",
        [PY, "scripts/make_panel.py", str(d / "green.yaml"), "--out", str(d / "green")])
    run(f"lp-{p['id']}-matte", "layered production: chroma mattes",
        [PY, "scripts/layers.py", "matte", str(d / "green"), "--chroma"])


def step_props(p, d, seeds):
    """Prop layers (notes/plan-layered-staging.md item 1, R5): 4B on green with the panel's background crop as the
    style reference, then chroma mattes. The pick gate is in step_pick."""
    if not p.get("props"):
        return
    pd = d / "props"
    pd.mkdir(exist_ok=True)
    b = p.get("bg_ref_box", [0, 0, 1, 0.2])
    t = Image.open(target_path(p, d)).convert("RGB")
    W, H = t.size
    t.crop((int(b[0] * W), int(b[1] * H), int(b[2] * W), int(b[3] * H))).save(pd / "style-ref.png")
    y = {"props": {k: {"text": v["text"], "size": v["size"]} for k, v in p["props"].items()}, "seeds": seeds,
         "green": GREEN, "ref": rel(pd / "style-ref.png")}
    (pd / "props.yaml").write_text(yaml.safe_dump(y, sort_keys=False, allow_unicode=True))
    run(f"lp-{p['id']}-props", "layered production: green-key prop layers",
        [PY, "scripts/layers_phase1.py", "props4b", "--props", str(pd / "props.yaml"), "--out", str(pd)])
    run(f"lp-{p['id']}-props-matte", "layered production: prop chroma mattes",
        [PY, "scripts/layers.py", "matte", str(pd), "--chroma"])


def on_grey(matte, path):
    L = Image.open(matte).convert("RGBA")
    g = Image.new("RGB", L.size, (150, 150, 150))
    g.paste(L, (0, 0), L)
    g.save(path)
    return path


def plate_forbid(p):
    """Objects the plate must count 0, strict (S5; Codex code review): plate_forbid, every prop layer's required
    objects and every character layer's props."""
    return sorted(set(p.get("plate_forbid", [])) | {o for P in (p.get("props") or {}).values() for o in P.get("require", {})}
                  | {o for L in p["layers"].values() for o in L.get("props", [])})


def object_gate(J, image, require, forbid):
    """Strict counts: each required object exactly its count, each forbidden object 0; a malformed count fails."""
    counts = {o: J.count(image, o, strict=True) for o in sorted(set(require) | set(forbid))}
    ok = all(counts[o] == n for o, n in require.items()) and all(counts[o] == 0 for o in forbid)
    return ok, counts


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
    base = json.loads(BASELINE.read_text())["cells"][p["id"]] if "reuse_from" in p else None
    if staging_panel(p):
        import staging as stg
        if (d / "scene.yaml").exists():
            raise SystemExit(f"{p['id']}: a scene.yaml from an earlier pick exists; use a fresh --out")
        verify_reuse(p, d)
        own = stg.owned_objects({w: L.get("props", []) for w, L in p["layers"].items()}, p.get("props"))
        out["objects"] = {}

    def gate(who, lp):  # S5/T5: no layer draws an object another layer declares and it does not
        fb = stg.forbidden_for(who, own)
        ok, counts = object_gate(J, on_grey(ROOT / lp, d / f"check-{who}-on-grey.png"), {}, fb) if fb else (True, {})
        out["objects"][who] = {"layer": rel(lp), "forbid": fb, "counts": counts, "ok": ok}
        log(d, {"event": "object_gate", "layer": who, "file": rel(lp), "forbid": fb, "counts": counts, "ok": ok})
        return ok
    for who in p["layers"]:
        if who in p.get("share_layers", {}):  # R3 / Codex: e08 s42 uses exactly e08 s7's new layer
            sib = d.parent / p["share_layers"][who] / "pick.json"
            src = ROOT / json.loads(sib.read_text())["layers"][who]
            m = d / "green" / "mattes" / src.name
            m.parent.mkdir(parents=True, exist_ok=True)
            m.write_bytes(src.read_bytes())
            if sha256(m) != sha256(src):
                raise SystemExit(f"{p['id']}: shared {who} copy differs")
            n = m.name.split("__s")[-1].split("__")[0]
            Lm = Image.open(m).convert("RGBA")
            paper = Image.new("RGB", Lm.size, PAPER)
            paper.paste(Lm, (0, 0), Lm)
            paper.save(d / f"layer-{who}-s{n}-on-paper.png")
            out["layers"][who] = rel(m) if gate(who, m) else None
            out["rows"][who] = [{"seed": int(n), "layer": rel(m), "pass": {"shared": True}, "shared_from": rel(src),
                                 "sha256": sha256(m)}]
            out["thresholds"][who] = {}
            continue
        if who in p.get("reuse_layers", []):  # frozen v1 layer (R1): no pick, the copied matte is the layer
            m = d / "green" / "mattes" / Path(base["files"][f"matte:{who}"]["path"]).name
            n = m.name.split("__s")[-1].split("__")[0]
            Lm = Image.open(m).convert("RGBA")
            paper = Image.new("RGB", Lm.size, PAPER)
            paper.paste(Lm, (0, 0), Lm)
            paper.save(d / f"layer-{who}-s{n}-on-paper.png")
            out["layers"][who] = rel(m) if gate(who, m) else None
            out["rows"][who], out["thresholds"][who] = [{"seed": int(n), "layer": rel(m), "pass": {"reused": True}}], {}
            continue
        sl = [(s, d / "green" / f"{p['id']}-{who}-green__s{s}.png",
               d / "green" / "mattes" / f"{p['id']}-{who}-green__s{s}__layer.png") for s in seeds]
        while True:  # staging panels: a seed whose layer draws a forbidden object is skipped, the next one tried
            pick, rows, thr = pick_layer(J, target, loc.get("chars", []), who, sl, d, facing_gate=p.get("anchor") != "bbox")
            if not pick or not staging_panel(p) or gate(who, pick):
                break
            n0, sl = len(sl), [x for x in sl if Path(x[2]) != Path(pick)]
            pick = None
            if len(sl) == n0:  # the pick was not one of the candidates (e.g. a mirrored copy): stop, fail closed
                break
        out["layers"][who] = rel(pick) if pick else None
        out["rows"][who], out["thresholds"][who] = rows, thr
    if staging_panel(p):
        for pid, P in (p.get("props") or {}).items():  # R5 pick: components, required and forbidden counts
            fb = sorted(set(P.get("forbid", [])) | {"person", *CAST.ids} | set(stg.forbidden_for(pid, own)))
            rows, pick = [], None
            for s_ in seeds:
                m = d / "props" / "mattes" / f"{pid}__s{s_}__layer.png"
                row = {"seed": s_, "layer": rel(m) if m.exists() else None}
                if not m.exists():
                    rows.append({**row, "error": "no matte"})
                    continue
                Lm = Image.open(m).convert("RGBA")
                paper = Image.new("RGB", Lm.size, PAPER)
                paper.paste(Lm, (0, 0), Lm)
                paper.save(d / f"layer-{pid}-s{s_}-on-paper.png")
                cok, cinfo = stg.components_ok(Lm)
                vis = stg.visible_rows(Lm, P["box"], *p["size"], P.get("align"))  # fail closed in the pick, not in compose
                cinfo["visible_rows"] = vis
                cok = cok and vis >= 0.05 * p["size"][1]
                ook, counts = object_gate(J, on_grey(m, d / f"check-{pid}-s{s_}-on-grey.png"), P.get("require", {}), fb) \
                    if cok else (False, {})
                row.update(components=cinfo, counts=counts, forbid=fb, pass_={"components": cok, "objects": ook})
                row["pass"] = row.pop("pass_")
                rows.append(row)
                log(d, {"event": "prop_seed", "prop": pid, **row})
                if cok and ook and pick is None:
                    pick = m
            out["layers"][pid] = rel(pick) if pick else None
            out["rows"][pid], out["thresholds"][pid] = rows, {"rule": "R5"}
    out["layerable"] = all(out["layers"].values())
    if staging_panel(p):  # bind the chosen files (Codex code review r3): compose checks these hashes
        out["layer_sha256"] = {w: sha256(ROOT / v) for w, v in out["layers"].items() if v}
        out["staging_params"] = staging_params(p)
        out["spec_sha256"] = spec_sha(p)
    out["needs_review"] = {"pick_sheet": "mandatory (pose, expression, props, cut-off torso are not auto-checked)",
                           "mirrored": [w for w, t in out["thresholds"].items() if t.get("orientation", {}).get("flip")]}
    (d / "pick.json").write_text(json.dumps(out, indent=2))
    log(d, {"event": "pick", "layers": out["layers"], "layerable": out["layerable"]})
    if out["layerable"]:
        scene = {"target": rel(target), "controls": [rel(target_path(p, d, p["control_seed"]))],
                 "layers": {w: v for w, v in out["layers"].items() if w in p["layers"]}, "z": {w: L["z"] for w, L in p["layers"].items()},
                 "props": {w: L.get("props", []) for w, L in p["layers"].items()},
                 "bg_ref_box": p.get("bg_ref_box", [0, 0, 1, 0.2]), "size": p["size"],
                 "scene": p["plate"].rstrip(". ") + "." + PLATE_TAIL, "fit_bottom": p.get("anchor") != "bbox",
                 "plate_require": p.get("plate_require", [])}
        if staging_panel(p):  # staging keys (notes/plan-layered-staging.md); absent keys leave the scene as before
            scene["plate_forbid"] = plate_forbid(p)
            for k in ("height_ratio", "contact"):
                if k in p:
                    scene[k] = p[k]
            scene["prop_layers"] = {pid: {"path": out["layers"][pid], "box": P["box"], "z": P["z"],
                                          **({"align": P["align"]} if "align" in P else {})}
                                    for pid, P in (p.get("props") or {}).items()}
            scene["layers"] = {w: v for w, v in out["layers"].items() if w in p["layers"]}
            scene["pick_sha256"] = sha256(d / "pick.json")  # binds scene, plates and compose to this pick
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
    if staged(p, d):
        verify_reuse(p, d)
        verify_pick(p, d)
        if list((d / "layers" / "plates").glob("plate-*.png")):
            raise SystemExit(f"{p['id']}: plates from an earlier run exist; use a fresh --out")
    run(f"lp-{p['id']}-plates", "layered production: FLUX.2 klein 4B plates (FLUX 3 retired 2026-12-25)",
        [PY, "scripts/layers_phase1.py", "plates4b", "--scene", str(d / "scene.yaml"), "--out", str(d / "layers")])
    if staged(p, d):  # bind the plate set to this pick (Codex code review r2)
        pl = {x.name: sha256(x) for x in sorted((d / "layers" / "plates").glob("plate-*.png"))}
        (d / "layers" / "plates.json").write_text(json.dumps({"pick_sha256": sha256(d / "pick.json"), "plates": pl}, indent=2))


def verify_pick(p, d):
    """scene.yaml was written by the current pick.json (its sha256 is recorded in the scene)."""
    sc = yaml.safe_load((d / "scene.yaml").read_text())
    if sc.get("pick_sha256") != sha256(d / "pick.json"):
        raise SystemExit(f"{p['id']}: scene.yaml does not belong to the current pick.json")
    pk = json.loads((d / "pick.json").read_text())
    if pk.get("spec_sha256") != spec_sha(p):  # any edit of this panel's spec after the pick (keys, counts, text)
        raise SystemExit(f"{p['id']}: the panel spec changed after the pick; use a fresh --out")
    used = {**sc["layers"], **{k: v["path"] for k, v in sc.get("prop_layers", {}).items()}}
    if used != pk["layers"] or set(pk.get("layer_sha256", {})) != set(used):
        raise SystemExit(f"{p['id']}: scene.yaml layers differ from the pick, or a chosen layer has no hash")
    for w, h in pk["layer_sha256"].items():
        if sha256(ROOT / pk["layers"][w]) != h:
            raise SystemExit(f"{p['id']}: chosen layer {w} changed after the pick")
    want = staging_params(p)
    if pk.get("staging_params") != want:  # recorded at pick time: a spec edited after the pick does not match it
        raise SystemExit(f"{p['id']}: the spec's staging parameters changed after the pick")
    got = {"size": sc.get("size"), "plate_forbid": sc.get("plate_forbid"), "height_ratio": sc.get("height_ratio"),
           "contact": sc.get("contact"),
           "props": {k: {"box": v["box"], "z": v["z"], "align": v.get("align")} for k, v in sc.get("prop_layers", {}).items()}}
    if want != got:  # the scene's staging parameters are the spec's (the pick's visibility gate used these)
        raise SystemExit(f"{p['id']}: scene.yaml staging parameters differ from the spec: {got} vs {want}")


def spec_sha(p):
    import hashlib
    return hashlib.sha256(json.dumps(p, sort_keys=True).encode()).hexdigest()


def staged(p, d):
    """A resume step (plates, compose) must verify if the spec has staging keys OR the recorded pick says it was a
    staging pick (Codex code review r7: removing the keys must not skip the checks)."""
    pj = d / "pick.json"
    return staging_panel(p) or (pj.exists() and "spec_sha256" in json.loads(pj.read_text()))


def staging_params(p):
    """What the pick's gates (visibility, objects) depended on; recorded in pick.json, checked on resume."""
    return {"size": p["size"], "plate_forbid": plate_forbid(p), "height_ratio": p.get("height_ratio"),
            "contact": p.get("contact"),
            "props": {k: {"box": P["box"], "z": P["z"], "align": P.get("align")} for k, P in (p.get("props") or {}).items()}}


def verify_plates(p, d):
    """the plates directory holds exactly the plates generated after the current pick."""
    pj = d / "layers" / "plates.json"
    if not pj.exists():
        raise SystemExit(f"{p['id']}: no plates.json (plates step not run after this pick)")
    rec = json.loads(pj.read_text())
    now = {x.name: sha256(x) for x in sorted((d / "layers" / "plates").glob("plate-*.png"))}
    if rec["pick_sha256"] != sha256(d / "pick.json") or rec["plates"] != now:
        raise SystemExit(f"{p['id']}: plates do not match the plates generated for the current pick")


def step_compose(p, d):
    if staged(p, d):
        verify_reuse(p, d)
        verify_pick(p, d)
        verify_plates(p, d)
    run(f"lp-{p['id']}-compose", "layered production: compose, background-only plate tone",
        [PY, "scripts/layers_phase1.py", "compose", "--scene", str(d / "scene.yaml"), "--tone", "bg",
         "--out", str(d / "layers")])
    ev = [json.loads(x) for x in open(d / "layers" / "phase1.jsonl")]
    props = {Path(e["image"]).name: e for e in ev if e.get("event") == "plate_props"}
    need = {x for L in p["layers"].values() for x in L.get("props", [])} | {"person", *CAST.ids}
    need |= set(yaml.safe_load((d / "scene.yaml").read_text()).get("plate_forbid", []))  # S5: same list as compose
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
    m = json.loads(man.read_text())
    if "staging" in m:  # S3/T3: show the contact rows and each layer's placed alpha box for the human check
        im = Image.open(comp).convert("RGB")
        dr = ImageDraw.Draw(im)
        for w, bb in m["staging"]["alpha_bbox_px"].items():
            if bb:
                dr.rectangle(bb, outline=(0, 120, 255), width=2)
                dr.text((bb[0] + 4, bb[1] + 4), w, fill=(0, 120, 255))
        c = m["staging"].get("contact") or {}
        if c.get("rows"):
            for r in c["rows"]:
                dr.line([(0, r), (im.width - 1, r)], fill=(255, 0, 0), width=1)
        for w, r in (c.get("tip_rows") or {}).items():
            if r is not None:
                dr.line([(0, r), (im.width - 1, r)], fill=(0, 170, 0), width=3)
                dr.text((8, r + 4), f"tip row ({w})", fill=(0, 170, 0))
        dr.text((6, im.height - 20), json.dumps({k: (v.get("failed") or "ok") for k, v in m["staging"].items()
                                                 if isinstance(v, dict) and "rule" in v})[:150], fill=(255, 0, 0))
        im.save(d / "staging-sheet.png")
        diag = prop_diagnostics(p, m)
        (d / "staging-diagnostics.json").write_text(json.dumps(diag, indent=2))
        log(d, {"event": "staging_diagnostics", **diag})


def prop_diagnostics(p, m):
    """S4/T1/T2 diagnostics on the placed prop layers (logged, never gating): `check` keys of a prop spec:
    top_le / left_le (fractions of H / W, on the placed alpha), meets_laptop (e07: over the pinned laptop span, the
    desk's top alpha row is within 4 px of the laptop's lowest edge in every column, none above it - 4)."""
    out = {}
    for pid, P in (p.get("props") or {}).items():
        L = next(x for x in m["layers"] if x["id"] == pid)
        a = np.asarray(Image.open(ROOT / L["rgba"]).getchannel("A")) > 127
        H_, W_ = a.shape
        ys, xs = np.nonzero(a)
        r = {"alpha_box": [int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())] if len(ys) else None}
        ck = P.get("check", {})
        if not len(ys):  # no visible alpha: every diagnostic fails
            out[pid] = {**r, **{k: {"ok": False, "note": "no visible alpha"} for k in ck}}
            continue
        if "top_le" in ck:
            r["top_le"] = {"top": round(ys.min() / H_, 4), "limit": ck["top_le"], "ok": bool(ys.min() / H_ <= ck["top_le"])}
        if "left_le" in ck:
            r["left_le"] = {"left": round(xs.min() / W_, 4), "limit": ck["left_le"], "ok": bool(xs.min() / W_ <= ck["left_le"])}
        if ck.get("meets_laptop"):
            lap = json.loads(BASELINE.read_text())["cells"][p["id"]]["laptop"]
            x0, x1 = lap["x_span"]
            tops = [int(np.nonzero(a[:, x])[0].min()) if a[:, x].any() else None for x in range(x0, x1 + 1)]
            miss = sum(t is None for t in tops)
            dev = [abs(t - lap["lower_edge_y"]) for t in tops if t is not None]
            r["meets_laptop"] = {"columns": len(tops), "missing": miss, "max_dev_px": max(dev) if dev else None,
                                 "ok": miss == 0 and bool(dev) and max(dev) <= 4}
        out[pid] = r
    return out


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
    if "TODO" in json.dumps(p):  # a layered_spec_stub.py stub not yet filled in
        raise SystemExit(f"{p.get('id')}: spec still has TODO entries (fill in the stub)")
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
    preflight_staging(p)


def preflight_staging(p):
    """notes/plan-layered-staging.md keys: fail before any model runs."""
    if not staging_panel(p):
        return
    pid = p["id"]

    def bad(msg):
        raise SystemExit(f"{pid}: {msg}")
    if p.get("anchor") != "bbox":
        bad("staging keys need anchor: bbox")
    if "reuse_from" in p:
        if not (ROOT / p["reuse_from"]).is_dir():
            bad(f"reuse_from {p['reuse_from']} missing")
        if not BASELINE.is_file() or pid not in json.loads(BASELINE.read_text())["cells"]:
            bad(f"no pinned baseline for {pid} in {rel(BASELINE)}")
        if not set(p.get("reuse_layers", [])) <= set(p["layers"]):
            bad("reuse_layers must name layers")
    zs = [L["z"] for L in p["layers"].values()]
    for k, P in (p.get("props") or {}).items():
        if k in p["layers"] or k in CAST.ids:
            bad(f"prop id {k} is a character id")
        for f in ("text", "size", "box", "z", "require"):
            if f not in P:
                bad(f"prop {k} needs {f}")
        x0, y0, x1, y1 = P["box"]
        if not (0 <= x0 < x1 <= 1 and 0 <= y0 < y1 <= 1.25):
            bad(f"prop {k} box {P['box']} (fractions [x0, y0, x1, y1], y up to 1.25)")
        if not (isinstance(P["require"], dict) and P["require"] and all(isinstance(n, int) and n >= 1 for n in P["require"].values())):
            bad(f"prop {k} require must map objects to counts >= 1")
        if P.get("align", "center") not in ("left", "right", "center"):
            bad(f"prop {k} align")
        zs.append(P["z"])
    if len(zs) != len(set(zs)):
        bad(f"z values must be distinct: {zs}")
    hr = p.get("height_ratio")
    if hr and not (hr["num"] != hr["den"] and {hr["num"], hr["den"]} <= set(p["layers"]) and 0 < hr["min"] <= hr["max"]):
        bad(f"height_ratio {hr}")
    c = p.get("contact")
    if c:
        if not ({c["left"], c["right"]} <= set(p["layers"]) and c["left"] != c["right"]):
            bad(f"contact layers {c}")
        for side in ("left", "right"):
            f0, f1 = c[f"{side}_rows"]
            if not 0 <= f0 < f1 <= 1 or c.get(f"{side}_feature", "edge") not in ("edge", "tip"):
                bad(f"contact {side} band/feature {c}")
        if not set(c.get("fixed", [])) <= {c["left"], c["right"]} or len(c.get("fixed", [])) > 1:
            bad(f"contact fixed {c.get('fixed')}")
    if not isinstance(p.get("staging_checks", []), list):
        bad("staging_checks must be a list")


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
    for i, p in enumerate(panels):
        preflight(p, seeds)
        for w, sib in p.get("share_layers", {}).items():  # the sibling must run first and own the layer
            if w not in p["layers"] or sib not in [q["id"] for q in panels[:i]]:
                raise SystemExit(f"{p['id']}: share_layers {w} from {sib}: not an earlier panel of this run")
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
    if staged(p, d) and (d / "pick.json").exists() and {"reuse", "target", "green", "props", "pick"} & set(steps):
        raise SystemExit(f"{p['id']}: {rel(d)} already has a pick; generation steps need a fresh --out")
    if True:
        if "reuse" in steps:
            step_reuse(p, d)
        if "target" in steps:
            step_target(p, d)
        if "green" in steps:
            step_green(p, d, seeds)
        if "props" in steps:
            step_props(p, d, seeds)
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
