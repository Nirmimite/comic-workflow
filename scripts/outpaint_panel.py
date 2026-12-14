#!/usr/bin/env python
"""Make balloon room in a finished panel: shrink it, anchor it away from the balloon area, and let the FLUX.2 klein 4B
edit model continue the background into the empty paper (mflux has no masked outpainting for klein/FLUX 3, so this is
an instruction edit with the padded panel as the primary image).

  outpaint_panel.py --panel P.png --anchor br --scale 0.72 --seeds 1 2 --out DIR [--lora train/loras/A5-step0001320.safetensors]

anchor: where the shrunk drawing sits: tl t tr l r bl b br (b = bottom-centre). Balloon space is the opposite side.
Writes DIR/<stem>__pad.png (the padded input) and DIR/<stem>__op-s<seed>.png + .json.
"""
import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from gen_batch import load, peak_gb, reset_peak  # noqa: E402

PROMPT = ("Extend this pencil comic panel into the blank paper area around it: continue the same room and background "
          "(walls, window, city skyline, desk) seamlessly in the same monochrome graphite pencil and ink style. Keep the "
          "character, pose, face and every object already drawn exactly unchanged. The empty area stays calm and "
          "uncluttered (background only, no new characters, no objects in front). No text, no speech bubbles, no logos.")


def pad(img: Image.Image, scale: float, anchor: str) -> Image.Image:
    W, H = img.size
    w, h = int(W * scale) // 16 * 16, int(H * scale) // 16 * 16
    small = img.resize((w, h), Image.LANCZOS)
    a = np.asarray(img.convert("RGB"), dtype=float).reshape(-1, 3)
    lum = a.mean(1)
    paper = tuple(int(v) for v in a[lum >= np.quantile(lum, 0.9)].mean(0))
    canvas = Image.new("RGB", (W, H), paper)
    x = {"l": 0, "c": (W - w) // 2, "r": W - w}["l" if "l" in anchor else "r" if "r" in anchor else "c"]
    y = {"t": 0, "m": (H - h) // 2, "b": H - h}["t" if "t" in anchor else "b" if "b" in anchor else "m"]
    canvas.paste(small, (x, y))
    return canvas


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--panel", required=True)
    ap.add_argument("--anchor", default="br")
    ap.add_argument("--scale", type=float, default=0.72)
    ap.add_argument("--seeds", type=int, nargs="+", default=[1, 2])
    ap.add_argument("--lora")
    ap.add_argument("--steps", type=int, default=4)
    ap.add_argument("--prompt", default=PROMPT)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    src = Image.open(a.panel).convert("RGB")
    stem = Path(a.panel).stem
    padded = pad(src, a.scale, a.anchor)
    pad_path = out / f"{stem}__pad.png"
    padded.save(pad_path)
    t = time.time()
    model = load("flux2-4b", 8, a.lora)
    print(f"[gen] load_s: {time.time() - t:.1f}", flush=True)
    for i, seed in enumerate(a.seeds, 1):
        reset_peak()
        t = time.time()
        img = model.generate_image(seed=seed, prompt=a.prompt, image_paths=[str(pad_path)], width=src.width,
                                   height=src.height, num_inference_steps=a.steps)
        dt = time.time() - t
        o = out / f"{stem}__op-s{seed}.png"
        img.image.save(o)
        (o.with_suffix(".json")).write_text(json.dumps({
            "source_panel": a.panel, "anchor": a.anchor, "scale": a.scale, "seed": seed, "lora": a.lora,
            "steps": a.steps, "prompt": a.prompt, "image_s": round(dt, 2), "mlx_peak_gb": round(peak_gb(), 2)}, indent=2))
        print(f"[gen] image {i}/{len(a.seeds)} {stem} seed={seed} image_s: {dt:.2f} mlx_peak_gb: {peak_gb():.2f}", flush=True)


if __name__ == "__main__":
    main()
