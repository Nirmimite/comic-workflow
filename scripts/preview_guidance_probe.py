#!/usr/bin/env python
"""Re-render training previews from the undistilled Base 4B + a LoRA at several CFG guidance values.
mflux uses the config's `guidance` ONLY for previews (training noise prediction passes guidance=None),
so this tells us which preview setting shows what the checkpoint actually learned."""
import argparse, time
from pathlib import Path
from mflux.models.common.config import ModelConfig
from mflux.models.flux2.variants import Flux2Klein
from PIL import Image, ImageDraw
ROOT = Path(__file__).resolve().parent.parent
ap = argparse.ArgumentParser()
ap.add_argument("--lora", required=True); ap.add_argument("--out", required=True)
ap.add_argument("--guidance", type=float, nargs="+", default=[1.0, 3.5, 5.0])
ap.add_argument("--steps", type=int, default=28); ap.add_argument("--seed", type=int, default=42)
a = ap.parse_args()
prompts = [(ROOT / f"train/data-A2/preview_{i}.txt").read_text().strip() for i in (1, 2, 3, 4)]
import sys; sys.path.insert(0, str(Path(__file__).resolve().parent))  # noqa: E401,E702
from licence_gate import adapter_sources, enforce_rows  # noqa: E402  the LoRA must pass the licence gate
enforce_rows(adapter_sources(a.lora), Path(a.lora).name)
m = Flux2Klein(quantize=8, model_config=ModelConfig.flux2_klein_base_4b(), lora_paths=[a.lora], lora_scales=[1.0])
out = Path(a.out); out.mkdir(parents=True, exist_ok=True); S = 320
sheet = Image.new("RGB", (S * 4 + 60, S * len(a.guidance)), "white"); d = ImageDraw.Draw(sheet)
for r, g in enumerate(a.guidance):
    d.text((4, r * S + S // 2), f"cfg {g}", fill="black")
    for c, p in enumerate(prompts):
        t = time.time()
        im = m.generate_image(seed=a.seed, prompt=p, num_inference_steps=a.steps, width=512, height=512, guidance=g).image
        im.save(out / f"p{c+1}_cfg{g}.png")
        sheet.paste(im.resize((S, S)), (60 + c * S, r * S))
        print(f"[gen] image cfg={g} p{c+1} image_s: {time.time()-t:.1f}", flush=True)
sheet.save(out / "sheet.png")
