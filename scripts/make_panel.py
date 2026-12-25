#!/usr/bin/env python
"""Production panel generator: text-free panel art for the existing compositor.

Routing since 2026-12-25 (Apache-2.0 only; notes/journal.md): every panel -> FLUX.2 klein 4B q8 (distilled, 4 steps),
no LoRA, 2 reference crops per character and the long canon prompt (the paper sweep's no-LoRA long-prompt arm: in the
author's blind labels 2 usable / 5 fix / 1 reject and no forbidden wings, against 0 / 6 / 2 and wings on 3 of 6 Dragons
for the short prompt; the automated sweep placement proxy favoured the short prompt, 70/70 vs 52/70, while the blind
side-placement check went the other way, 2/4 vs 3/4). Bounding boxes in a spec are ignored (FLUX 3 only).
Before: singles used the A5 LoRA and two-shots FLUX 3 Image Klein; both are retired (licence terms).
One model is loaded at a time (24 GB machine). Run through run.py for telemetry:

  run.py --project dpvd-prod --group panels --name demo --watch-dir '{run_dir}/out' -- \
      python scripts/make_panel.py production/panels-demo.yaml --out '{run_dir}/out'

Panel spec (YAML list under `panels:`):
  - id: p1-dragon-explains
    chars: [dragon]                 # cast character ids: one, or both (left-to-right order is in the text)
    text: "Medium shot, three-quarter view facing left. Vibe Dragon explaining calmly, one clawed finger raised."
    refs: [dragon-004-p4-pointing-3q]   # optional: override the default reference crops (pose-matched refs help views)
    bbox: [...]                     # optional, two-shots only: same format as eval/prompts.yaml
    seeds: [1, 2]                   # optional, default top-level `seeds` or [1, 2]
    size: [1024, 1024]              # optional [w, h], default top-level `size` or 1024x1024
Output: <out>/<id>__s<seed>.png + .json (prompt, route, model, refs, seed, timings), and <out>/contact.png.
"""
import argparse
import gc
import json
import sys
import time
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cast import CAST, rel as cast_rel  # noqa: E402
from gen_batch import build_prompt, load, peak_gb, reset_peak  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
LORA = CAST.lora  # the cast's single-character LoRA (casts/<cast>/cast.yaml)
ROUTES = {
    "single": {"model": "flux2-4b", "q": 8, "steps": 4, "lora": LORA},  # LORA is None for this cast (cast.yaml)
    "duo": {"model": "flux2-4b", "q": 8, "steps": 4, "lora": None},
}


def route_of(p):
    return "duo" if len(p["chars"]) > 1 else "single"


def prompt_of(p, canon, route):
    if not LORA:  # no LoRA: the long canon prompt (triggers mean nothing to the base model); no bbox (FLUX 3 only)
        sc = {"char": p["chars"][0] if route == "single" else "duo", "text": p["text"]}
        return build_prompt(sc, canon, use_bbox=False)
    if route == "single":
        return ", ".join([CAST.trigger(p["chars"][0]), CAST.style, p["text"].rstrip(".")]) + ", " + CAST.negative_tail
    sc = {"char": "duo", "text": p["text"]}  # two-shots run on the 4B model too, which takes no boxes
    return build_prompt(sc, canon, use_bbox=False)


def contact(out: Path, items):
    from PIL import Image, ImageDraw
    ims = [Image.open(out / f"{stem}.png").convert("RGB") for stem, _ in items]
    TW = 320
    TH = max(int(TW * im.height / im.width) for im in ims) if ims else TW
    cols = min(4, len(items)) or 1
    rows = (len(items) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * TW, rows * (TH + 18)), "white")
    d = ImageDraw.Draw(sheet)
    for k, ((stem, route), im) in enumerate(zip(items, ims)):
        im.thumbnail((TW - 6, TH - 6))
        x, y = (k % cols) * TW, (k // cols) * (TH + 18)
        sheet.paste(im, (x + 3, y + 18))
        d.text((x + 4, y + 3), f"{stem} [{route}]"[:52], fill="black")
    sheet.save(out / "contact.png")



def check_panels(panels):
    bad = [p["id"] for p in panels if any(c not in CAST.ids for c in p["chars"])]
    if bad:
        raise SystemExit(f"panels {bad} name characters outside the cast {CAST.ids}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("spec")
    ap.add_argument("--out", required=True)
    ap.add_argument("--only", nargs="*", help="panel ids (prefix match)")
    a = ap.parse_args()
    spec = yaml.safe_load(Path(a.spec).read_text())
    canon, default_refs = CAST.canon, CAST.refs
    panels = [p for p in spec["panels"] if not a.only or any(p["id"].startswith(o) for o in a.only)]
    check_panels(panels)  # before any model loads
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    jobs = [(p, s) for p in panels for s in p.get("seeds", spec.get("seeds", [1, 2]))]
    done, n = [], 0
    for route in ("single", "duo"):  # one model in memory at a time
        rj = [(p, s) for p, s in jobs if route_of(p) == route]
        if not rj:
            continue
        R = ROUTES[route]
        if R["lora"] and not Path(R["lora"]).exists():
            raise SystemExit(f"missing LoRA {R['lora']}")
        t = time.time()
        model = load(R["model"], R["q"], str(R["lora"]) if R["lora"] else None)
        print(f"[gen] load_s: {time.time() - t:.1f} route={route} model={R['model']}", flush=True)
        for p, seed in rj:
            n += 1
            refs = p.get("refs") or [x for c in p["chars"] for x in default_refs[c][:2]]
            ref_paths = [str(CAST.refs_dir / f"{x}.png") for x in refs]
            w, h = p.get("size", spec.get("size", [1024, 1024]))
            prompt = prompt_of(p, canon, route)
            reset_peak()
            t = time.time()
            img = model.generate_image(seed=seed, prompt=prompt, image_paths=ref_paths, width=w, height=h,
                                       num_inference_steps=R["steps"])
            dt = time.time() - t
            stem = f"{p['id']}__s{seed}"
            img.image.save(out / f"{stem}.png")
            meta = {"panel": p["id"], "route": route, "model": R["model"], "q": R["q"], "steps": R["steps"],
                    "lora": cast_rel(R["lora"]), "chars": p["chars"],
                    "refs": refs, "bbox": False, "seed": seed, "size": [w, h],
                    "prompt": prompt, "image_s": round(dt, 2), "mlx_peak_gb": round(peak_gb(), 2), "spec": str(a.spec)}
            (out / f"{stem}.json").write_text(json.dumps(meta, indent=2))
            done.append((stem, route))
            print(f"[gen] image {n}/{len(jobs)} {p['id']} seed={seed} route={route} image_s: {dt:.2f} "
                  f"mlx_peak_gb: {meta['mlx_peak_gb']}", flush=True)
        del model
        gc.collect()
        import mlx.core as mx
        (getattr(mx, "clear_cache", None) or mx.metal.clear_cache)()
    contact(out, done)
    print(f"[gen] done panels={len(panels)} images={len(done)} contact={out / 'contact.png'}", flush=True)


if __name__ == "__main__":
    main()
