#!/usr/bin/env python
"""Text/bubble removal pass over data/crops (Stage 2). FLUX 3 Image Klein edit, one reference = the crop.

Run through run.py for telemetry. Writes data/crops_clean/<char>/<same name>.png + .json (prompt, seed, timing)
and prints [gen] lines for run.py. Originals in data/crops are never modified.
"""
import argparse
import json
import time
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
PROMPT = (
    "The same illustration with every speech bubble, caption, panel number and all written text removed: no letters, "
    "words, numbers or symbols anywhere, including on mugs, books, hoodies, laptops, screens, signs and whiteboards, "
    "which are now blank. Where a bubble or text was, continue the background naturally. Keep the characters, their "
    "pose, expression, proportions, spectacles, horns, whiskers and scales, the composition and the detailed graphite "
    "and ink rendering on warm ivory paper exactly the same."
)


def fit16(w, h, max_side=1024):
    s = min(1.0, max_side / max(w, h))
    return max(256, int(w * s) // 16 * 16), max(256, int(h * s) // 16 * 16)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("-q", "--quantize", type=int, default=8)
    ap.add_argument("--seed", type=int, default=3)
    ap.add_argument("--only", nargs="*", help="substring filters on crop file names")
    a = ap.parse_args()
    raise SystemExit("cleanup_crops.py used FLUX 3 Image Klein, which is retired from this pipeline (FLUX 3 Image Klein licence 4(b)/8(a), notes/journal.md 2026-12-25); "
                     "remove lettering with FLUX.2 klein 4B edits or by hand")
    import mlx.core as mx
    from mflux.models.common.config import ModelConfig
    from mflux.models.flux3.variants import Flux3KleinEdit

    rows = [json.loads(l) for l in open(ROOT / "data/crops/manifest.jsonl")]
    if a.only:
        rows = [r for r in rows if any(o in r["file"] for o in a.only)]
    t = time.time()
    model = Flux3KleinEdit(quantize=a.quantize, model_config=ModelConfig.flux3_image_klein())
    print(f"[gen] load_s: {time.time() - t:.1f}", flush=True)
    for i, r in enumerate(rows, 1):
        src = ROOT / r["file"]
        dst = ROOT / "data/crops_clean" / src.parent.name / src.name
        dst.parent.mkdir(parents=True, exist_ok=True)
        if dst.exists():
            print(f"[gen] image {i}/{len(rows)} {src.stem} skip-existing", flush=True)
            continue
        w, h = fit16(*Image.open(src).size)
        mx.reset_peak_memory()
        t = time.time()
        img = model.generate_image(seed=a.seed, prompt=PROMPT, image_paths=[str(src)], width=w, height=h)
        dt_s = time.time() - t
        img.image.save(dst)
        meta = {**r, "clean_file": str(dst.relative_to(ROOT)), "edit_model": f"flux3-image-klein-q{a.quantize}",
                "seed": a.seed, "prompt": PROMPT, "size_out": [w, h], "image_s": round(dt_s, 2),
                "mlx_peak_gb": round(mx.get_peak_memory() / 1024**3, 2), "approved": None}
        dst.with_suffix(".json").write_text(json.dumps(meta, indent=2))
        print(f"[gen] image {i}/{len(rows)} {src.stem} image_s: {dt_s:.2f} mlx_peak_gb: {meta['mlx_peak_gb']}", flush=True)


if __name__ == "__main__":
    main()
