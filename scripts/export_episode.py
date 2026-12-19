#!/usr/bin/env python
"""Stage 4 bridge (notes/plan-stage4-hookup.md + Codex revision): layered panels -> a comic-repo episode's art/.

  export_episode.py SPEC.yaml EPISODE_DIR [--out D] [--preflight-only] [--no-generate]
                    [--use PANEL=path/to/<candidate>__layers.json ...] [--allow-flat PANEL ...]

SPEC is a make_layered spec whose panel ids are the episode's panel ids. The bridge never writes story or dialogue
fields; it only sets a panel's `art` (and only if empty or already art/<pid>.png). Per exported panel it writes
art/<pid>.png (byte copy of a composite whose manifest recomposes to it exactly), art/<pid>.provenance.json and
art/<pid>.pick-sheet.png into the episode. No silent flat fallback.

Preflight (before any model): episode.json present; the studio validator (structure, no assets) passes; every spec
panel id is an episode panel; integrated-grid-v1 -> spec size [1024, 1024] and every bbox top >= BBOX_TOP_MIN.
Clearance (exact, from the manifest): per character, alpha share above y = 0.42*H, alpha pixels inside that panel's
own bubble box and inside its tail triangle (episode.json geometry, the same formulas as studio.mjs integratedPanel).
Any bubble overlap -> needs_review "balloon_overlap". Nominal checks: the rendered page stays a required visual check.
"""
import argparse
import datetime
import os
import hashlib
import json
import shutil
import time
import subprocess
import sys
from pathlib import Path

import numpy as np
import yaml
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from paths import COMIC_REPO as COMIC  # noqa: E402
STUDIO = COMIC / "framework/scripts/studio.mjs"
from paths import PY  # noqa: E402
BBOX_TOP_MIN = 450
# production episodes, or this repo's test fixtures (the public repo stays untouched until Anuj's OK)
EPISODE_ROOTS = [COMIC / ".local/episodes", ROOT / "runs/stage4/episodes"]
BALLOON_Y = 0.42
TIP_MAX = 0.03  # tail tip must land within 3% of the panel width of its speaker
SPEC_SHA, LAYER_SEEDS = None, None
DISPLAY = 960  # studio.mjs integratedComposition panel size: tail offsets (80, 110, 30 px) are in these units


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def rel(p):
    return os.path.relpath(Path(p).resolve(), ROOT)  # never absolute


def studio_validate(ep_dir):
    js = (f"import {{validate}} from {json.dumps(str(STUDIO))}; import fs from 'fs';"
          f"const d={json.dumps(str(ep_dir))}; const ep=JSON.parse(fs.readFileSync(d+'/episode.json','utf8'));"
          "console.log(JSON.stringify(validate(ep,d,{assets:false})));")
    r = subprocess.run(["node", "--input-type=module", "-e", js], capture_output=True, text=True,
                       cwd=COMIC / "framework")
    if r.returncode:
        raise SystemExit("studio validate could not run (comic repo node_modules installed?): "
                         + next((x for x in r.stderr.splitlines() if "Error" in x), r.stderr.strip()[-300:]))
    return json.loads(r.stdout.strip().splitlines()[-1])


def preflight(spec, ep_dir):
    if not any(ep_dir.is_relative_to(r.resolve()) and ep_dir != r.resolve() for r in EPISODE_ROOTS):
        raise SystemExit(f"{ep_dir} is not inside {[str(r) for r in EPISODE_ROOTS]}")
    epf = ep_dir / "episode.json"
    if not epf.is_file():
        raise SystemExit(f"no episode.json in {ep_dir}")
    ep = json.loads(epf.read_text())
    ids = {p["id"] for p in ep["panels"]}
    integrated = ep.get("template") == "integrated-grid-v1"
    for p in spec["panels"]:
        if p["id"] not in ids:
            raise SystemExit(f"spec panel {p['id']} is not an episode panel ({sorted(ids)})")
        art = next(x for x in ep["panels"] if x["id"] == p["id"]).get("art")
        if art not in (None, "", f"art/{p['id']}.png"):
            raise SystemExit(f"{p['id']}: episode art is {art!r}, not art/{p['id']}.png; refusing to overwrite")
        if integrated:
            if list(p["size"]) != [1024, 1024]:
                raise SystemExit(f"{p['id']}: integrated-grid-v1 needs square art; spec size {p['size']}")
            for b in p.get("bbox", []):
                if b["bbox"][0] < BBOX_TOP_MIN:
                    raise SystemExit(f"{p['id']}: {b['id']} bbox top {b['bbox'][0]} < {BBOX_TOP_MIN} (balloon region)")
    import make_layered
    for p in spec["panels"]:
        make_layered.preflight(p, spec.get("layer_seeds", [1, 2, 3, 4]))
    errs = studio_validate(ep_dir)  # last: needs the comic repo's node_modules
    if errs:
        raise SystemExit("studio validate (structure): " + "; ".join(errs))
    return ep


def placed_alpha(L, W, H):
    """the layer's alpha placed exactly as iterate.recompose places its source."""
    im = Image.open(ROOT / L["layer"]).convert("RGBA")
    im = im.resize((max(1, int(im.width * L["scale"])), max(1, int(im.height * L["scale"]))), Image.LANCZOS)
    x0, y0 = int(L["x"]), int(L["y"])
    full = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    cx0, cy0 = max(0, -x0), max(0, -y0)
    full.paste(im.crop((cx0, cy0, min(im.width, W - x0), min(im.height, H - y0))), (x0 + cx0, y0 + cy0))
    return np.asarray(full)[..., 3] > 127


def _cubic(p0, p1, p2, p3, n=48):
    t = np.linspace(0, 1, n)[:, None]
    return ((1 - t) ** 3 * p0 + 3 * (1 - t) ** 2 * t * p1 + 3 * (1 - t) * t ** 2 * p2 + t ** 3 * p3).tolist()


def balloon_masks(d, W, H):
    """studio.mjs integratedPanel path (display units, size 960) rasterised at art size, stroke 4 incl.; returns
    (balloon body without the tail triangle, tail triangle)."""
    S = DISPLAY
    b = d["bubble"]
    bx, by, bw, bh, ax, ay = b["x"] * S, b["y"] * S, b["w"] * S, b["h"] * S, d["anchorX"] * S, d["anchorY"] * S
    start = max(bx + 80, min(bx + bw - 110, ax))
    P = lambda x, y: np.array([x, y], float)
    pts = [P(bx + bw * .5, by)]
    pts += _cubic(pts[-1], P(bx + bw * .88, by - 4), P(bx + bw, by + bh * .08), P(bx + bw, by + bh * .48))
    pts += _cubic(P(bx + bw, by + bh * .48), P(bx + bw + 3, by + bh * .84), P(bx + bw * .86, by + bh), P(start + 30, by + bh))
    tail = [P(start + 30, by + bh), P(ax, ay), P(start, by + bh)]
    pts += [tail[1], tail[2]]
    pts += _cubic(P(start, by + bh), P(bx + bw * .1, by + bh + 2), P(bx, by + bh * .9), P(bx, by + bh * .52))
    pts += _cubic(P(bx, by + bh * .52), P(bx - 2, by + bh * .12), P(bx + bw * .12, by), P(bx + bw * .5, by))
    k = (W / S, H / S)
    sc = lambda q: (float(q[0]) * k[0], float(q[1]) * k[1])
    sw = max(1, round(4 * k[0]))
    whole, tri = Image.new("L", (W, H), 0), Image.new("L", (W, H), 0)
    ImageDraw.Draw(whole).polygon([sc(q) for q in pts], fill=1, outline=1, width=sw)
    ImageDraw.Draw(tri).polygon([sc(q) for q in tail], fill=1)
    whole, tri = np.asarray(whole).astype(bool), np.asarray(tri).astype(bool)
    return whole & ~tri, tri


def clearance(man, W, H, panel):
    dlg = (panel.get("dialogue") or [None])[0]
    masks = balloon_masks(dlg, W, H) if dlg and dlg.get("bubble") else None
    out = {}
    for L in man["layers"]:
        a = placed_alpha(L, W, H)
        n = int(a.sum())
        ys = np.where(a.any(1))[0]
        hint = None
        if len(ys):  # head-top centre: mean x of the figure's top 8% of rows -> a suggested speaker anchor
            band = a[ys[0]:ys[0] + max(1, int(0.08 * (ys[-1] - ys[0] + 1)))]
            hint = {"anchorX": round(float(np.where(band.any(0))[0].mean()) / W, 3),
                    "anchorY": round(min(0.95, max(0.43, float(ys[0]) / H)), 3)}
        tip = None
        if dlg and n:  # distance from the tail tip to the nearest pixel of this character, in panel widths
            yy, xx = np.nonzero(a)
            tip = round(float(np.sqrt(((xx - dlg["anchorX"] * W) ** 2 + (yy - dlg["anchorY"] * H) ** 2).min())) / W, 4)
        r = {"alpha_px": n, "top_y": round(float(ys[0]) / H, 4) if len(ys) else None, "anchor_hint": hint,
             "tip_dist": tip,
             "share_above_042": round(float(a[:int(BALLOON_Y * H)].sum()) / max(n, 1), 4)}
        if masks:
            r["bubble_px"] = int((a & masks[0]).sum())
            r["tail_px"] = int((a & masks[1]).sum())
        out[L["id"]] = r
    return out, bool(masks)



def green_record(layer_png) -> Path:
    """The generation record (.json) of a green-key layer: <dir>/green/mattes/<stem>__layer[__mirror].png ->
    <dir>/green/<stem>.json."""
    g = Path(layer_png)
    stem = g.name.split("__layer")[0]
    return g.parent.parent / f"{stem}.json"


def manifest_chain(mp: Path):
    """[mp, its parent, ...]: loop candidates record the manifest they were made from in `parent`."""
    chain, seen = [], set()
    while mp and str(mp) not in seen:
        seen.add(str(mp))
        mp = ROOT / mp if not Path(mp).is_absolute() else Path(mp)
        if not mp.is_file():
            break
        chain.append((mp, json.loads(mp.read_text())))
        mp = chain[-1][1].get("parent")
    return chain


def generation(pd: Path, pid: str, p: dict, man, mp):
    """Models and LoRA of the pixels actually in the composite, read from their own generation records:
    flat -> the target image; layered -> each layer's original green-key image (followed through the manifest's
    parent chain, mirrored layers included) + the plate, plus every edit-loop step that REPLACED a layer's source (an
    expression edit made by a generator). Placement-only loop steps (move, resize, remove) use no generator and add
    nothing. The target of a layered panel only guides placement."""
    def rec(j):
        j = ROOT / j if not Path(j).is_absolute() else Path(j)
        if not j.is_file():
            return {"record": rel(j), "missing": True}
        m = json.loads(j.read_text())
        return {"record": rel(j), "model": m.get("model"), "q": m.get("q"), "lora": m.get("lora")}
    out = {"target": rec(pd / "target" / f"{pid}__s{p['target_seed']}.json")}
    if man is None:
        out["in_composite"] = ["target"]
    else:
        chain = manifest_chain(mp)
        out["in_composite"] = ["plate"]
        out["plate"] = {"image": man.get("plate"), "model": Path(man.get("plate", "")).stem.split("__")[0].removeprefix("plate-")}
        for L in man["layers"]:
            edits = []
            for (m_path, m), (_, parent) in zip(chain, chain[1:]):
                src = {x["id"]: x["layer"] for x in m["layers"]}.get(L["id"])
                psrc = {x["id"]: x["layer"] for x in parent["layers"]}.get(L["id"])
                if src != psrc:  # this loop step replaced the layer's pixels with a generated edit
                    loop = m_path.parent / "loop.jsonl"
                    start = next((json.loads(x) for x in open(loop) if '"event": "start"' in x), {}) if loop.is_file() else {}
                    edits.append({"record": rel(loop), "lora": start.get("lora", "not recorded (loop run before 2026-12-19)")})
            original = next((x["layer"] for x in chain[-1][1]["layers"] if x["id"] == L["id"]), L["layer"]) if chain else L["layer"]
            out[f"layer_{L['id']}"] = {**rec(green_record(original)), "edits": edits}
            out["in_composite"].append(f"layer_{L['id']}")
    used = []
    for k in out["in_composite"]:
        v = out[k]
        used += [v.get("lora")] + [e["lora"] for e in v.get("edits", [])]
    loras = sorted({str(x) for x in used if x and not str(x).startswith("not recorded")})
    out["lora"] = loras[0] if len(loras) == 1 else (loras or None)
    if any(str(x).startswith("not recorded") for x in used):
        out["lora_note"] = "an edit loop that replaced a layer did not record its LoRA (run before 2026-12-19)"
    return out


def export_panel(p, d, ep, ep_dir, use=None, flat=False):
    pid = p["id"]
    pd = d / pid
    if flat:
        comp = pd / "target" / f"{pid}__s{p['target_seed']}.png"
        man, mp = None, None
    else:
        mp = Path(use) if use else pd / f"{pid}__layers.json"
        if not mp.name.endswith("__layers.json") or not mp.resolve().is_relative_to(pd.resolve()):
            raise SystemExit(f"{pid}: --use must be a <candidate>__layers.json under {rel(pd)}")
        comp = mp.with_name(mp.name.replace("__layers.json", ".png"))
        man = json.loads(mp.read_text())
        if sorted(L["id"] for L in man["layers"]) != sorted(p["chars"]):
            raise SystemExit(f"{pid}: manifest layers {[L['id'] for L in man['layers']]} != spec chars {p['chars']}")
    if not comp.is_file():
        raise SystemExit(f"{pid}: composite {comp} missing")
    img = Image.open(comp).convert("RGB")
    W, H = img.size
    if [W, H] != list(p["size"]):
        raise SystemExit(f"{pid}: composite is {W}x{H}, spec size {p['size']}")
    rec = {"panel": pid, "route": "flat" if flat else "layered", "composite": rel(comp),
           "composite_sha256": sha(comp), "size": [W, H], "spec_panel": p, "spec_sha256": SPEC_SHA,
           "seeds": {"target": p["target_seed"], "control": p["control_seed"], "layers": LAYER_SEEDS},
           "models": generation(pd, pid, p, man, mp),
           "comic_workflow_git": subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True,
                                                text=True).stdout.strip(),
           "bridge_sha256": sha(__file__), "make_layered_sha256": sha(ROOT / "scripts/make_layered.py")}
    needs = []
    if not flat:
        from iterate import recompose
        diff = int(np.abs(np.asarray(recompose(man)).astype(int) - np.asarray(img).astype(int)).max())
        if diff:
            raise SystemExit(f"{pid}: manifest does not recompose to the composite (max diff {diff})")
        rec.update(manifest=rel(mp), recompose_max_diff=diff)
        pick = json.loads((pd / "pick.json").read_text())
        rec["picks"] = pick["layers"]
        rec["pick_reasons"] = {who: next(({k: r.get(k) for k in ("seed", "mirrored", "matte", "visible_green", "identity",
                                                                   "facing", "canon", "pass")}
                                          for r in rows if r.get("use") == pick["layers"][who]), None)
                               for who, rows in pick["rows"].items()}
        rec["pick_needs_review"] = pick["needs_review"]
        needs.append("pick_sheet: " + pick["needs_review"]["pick_sheet"])
        needs += [f"mirrored layer: {m}" for m in pick["needs_review"].get("mirrored", [])]
        if use:
            needs.append(f"loop edit exported from {rel(mp)}: judge verdict is not approval")
        panel = next(x for x in ep["panels"] if x["id"] == pid)
        cl, has_geo = clearance(man, W, H, panel)  # bubble_px = rendered balloon body (fill + stroke), tail_px = tail
        rec["clearance"] = cl
        rec["clearance_geometry"] = "episode dialogue bubble + tail" if has_geo else "none (no dialogue yet)"
        for who, r in cl.items():
            if r.get("bubble_px"):
                needs.append(f"balloon_overlap: {who} has {r['bubble_px']} px under the bubble")
            sp = next((d["speaker"].lower() for d in panel.get("dialogue", [])), None)
            if sp == who and r.get("tip_dist") is not None and r["tip_dist"] > TIP_MAX:
                needs.append(f"tail_off_speaker: tail tip {r['tip_dist']:.3f} W from the {who}; "
                             f"suggested anchor {r['anchor_hint']}")
            if r["share_above_042"] > 0:
                needs.append(f"above_balloon_line: {r['share_above_042']:.2%} of {who} above y=0.42")
    else:
        needs.append("flat route: no layers, loop edits fall back to blend")
    rec["needs_review"] = needs
    art = ep_dir / "art"
    art.mkdir(exist_ok=True)
    panel = next(x for x in ep["panels"] if x["id"] == pid)
    want = f"art/{pid}.png"
    if panel.get("art") not in (None, "", want):
        raise SystemExit(f"{pid}: episode art is {panel['art']!r}, not {want}; refusing to overwrite")
    shutil.copyfile(comp, ep_dir / want)
    if not flat:
        if not (pd / "pick-sheet.png").is_file():
            raise SystemExit(f"{pid}: layered panel without pick-sheet.png; not exported")
        shutil.copyfile(pd / "pick-sheet.png", art / f"{pid}.pick-sheet.png")
    (art / f"{pid}.provenance.json").write_text(json.dumps(rec, indent=2))
    panel["art"] = want
    return rec


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("spec")
    ap.add_argument("episode")
    ap.add_argument("--out")
    ap.add_argument("--preflight-only", action="store_true")
    ap.add_argument("--no-generate", action="store_true")
    ap.add_argument("--use", nargs="*", default=[], help="PANEL=manifest of an edited candidate")
    ap.add_argument("--allow-flat", nargs="*", default=[])
    a = ap.parse_args()
    spec = yaml.safe_load(open(a.spec))
    global SPEC_SHA, LAYER_SEEDS
    SPEC_SHA, LAYER_SEEDS = sha(a.spec), spec.get("layer_seeds", [1, 2, 3, 4])
    ep_dir = Path(a.episode).resolve()
    ep = preflight(spec, ep_dir)
    print("preflight ok:", [p["id"] for p in spec["panels"]])
    if a.preflight_only:
        return 0
    d = Path(a.out) if a.out else ROOT / "runs/layers/episodes" / ep["id"]
    if not a.no_generate:
        t0 = time.time()
        r = subprocess.run([PY, "scripts/make_layered.py", a.spec, "--out", str(d)], cwd=ROOT)
        print("make_layered exit", r.returncode)
        if r.returncode not in (0, 3):  # 3 = ran, some panel not layered (status.json says which)
            raise SystemExit(f"make_layered failed (exit {r.returncode}); nothing exported")
        if (d / "status.json").stat().st_mtime < t0:
            raise SystemExit("status.json is older than this run; nothing exported")
    status = json.loads((d / "status.json").read_text())
    use = dict(u.split("=", 1) for u in a.use)
    report = {}
    for p in spec["panels"]:
        pid = p["id"]
        if status.get(pid) == "layered":
            report[pid] = export_panel(p, d, ep, ep_dir, use=use.get(pid))["needs_review"]
        elif pid in a.allow_flat:
            report[pid] = export_panel(p, d, ep, ep_dir, flat=True)["needs_review"]
        else:
            report[pid] = f"NOT EXPORTED: {status.get(pid)}"
    ep["updatedAt"] = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")
    tmp = ep_dir / f"episode.json.{os.getpid()}.tmp"  # as studio.mjs writeJson: temp file + rename
    tmp.write_text(json.dumps(ep, indent=2, ensure_ascii=False) + "\n")
    tmp.replace(ep_dir / "episode.json")
    print(json.dumps(report, indent=2))
    return 0 if all(not isinstance(v, str) for v in report.values()) else 3


if __name__ == "__main__":
    raise SystemExit(main())
