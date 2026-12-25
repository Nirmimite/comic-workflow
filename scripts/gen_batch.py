#!/usr/bin/env python
"""Generate the held-out eval set (eval/prompts.yaml) with one model, loading it once.

Run it through scripts/run.py so telemetry is captured, e.g.
  run.py --project dpvd-baselines --group stage1 --name flux3-q8-refs --watch-dir '{run_dir}/out' -- \
      python scripts/gen_batch.py --model flux3 -q 8 --out '{run_dir}/out'

Prints machine-parseable lines picked up by run.py:
  [gen] load_s: 41.2
  [gen] image 3/20 e02-dragon-rear-server-rack seed=42 image_s: 18.4 mlx_peak_gb: 9.81
"""
import argparse
import json
import time
from pathlib import Path

import yaml

from cast import CAST

ROOT = Path(__file__).resolve().parent.parent
MODELS = {
    # name: (variant, config factory name, default steps)
    "flux2-4b": ("flux2", "flux2_klein_4b", 4),
    "flux2-9b": ("flux2", "flux2_klein_9b", 4),
    "flux3": ("flux3", "flux3_image_klein", 16),
    "qwen21": ("qwen21", "qwen_image_21", None),  # None = model default steps
}


def peak_gb():
    import mlx.core as mx
    f = getattr(mx, "get_peak_memory", None) or mx.metal.get_peak_memory
    return f() / 1024**3


def reset_peak():
    import mlx.core as mx
    f = getattr(mx, "reset_peak_memory", None) or mx.metal.reset_peak_memory
    f()


def build_prompt(sc: dict, canon: dict, use_bbox: bool) -> str:
    chars = list(CAST.ids) if sc["char"] == "duo" else [sc["char"]]
    parts = [sc["text"]]
    parts += [canon[c] for c in chars]
    parts += [f"Style: {canon['style']}", canon["forbid"]]
    prompt = " ".join(parts)
    if use_bbox and sc.get("bbox"):
        tags = " ".join(f"{CAST.name(b['id'])} <{b['id']}>." for b in sc["bbox"])
        prompt += " " + tags + " " + json.dumps(sc["bbox"])
    return prompt


def eval_prompt(sc: dict, canon: dict, refs: dict, a) -> tuple[str, list[str]]:
    """Prompt and reference paths for one eval scenario under the CLI flags in `a` (bbox, short_prompt, class_nouns,
    lora, refs_per_char, refs_per_char_zero)."""
    chars = list(CAST.ids) if sc["char"] == "duo" else [sc["char"]]
    r = [str(CAST.refs_dir / f"{x}.png") for c in chars for x in refs[c][: a.refs_per_char]]
    prompt = build_prompt(sc, canon, a.bbox)
    if a.short_prompt:  # LoRA captions are short; the canon paragraph can override the view words
        prompt = ", ".join([CAST.trigger(c, a.class_nouns) for c in chars] + [CAST.style, sc["text"].rstrip(".")]) \
            + ", " + CAST.negative_tail
    elif a.lora:
        prompt = ", ".join([CAST.trigger(c, False) for c in chars] + [CAST.style]) + ". " + prompt
    if a.refs_per_char_zero:
        r = []
    return prompt, r


RETIRED = {"flux3": "FLUX 3 Image Klein licence 4(b)/8(a), notes/journal.md 2026-12-25"}  # models the pipeline no longer loads


def load(model: str, q: int | None, lora=None, lora_scale=1.0, txt2img=False):
    """Load one image model. Refuses retired models and any LoRA whose training data does not pass the licence gate
    (scripts/licence_gate.py; no dpvd LoRA does)."""
    if model in RETIRED:
        raise SystemExit(f"{model} is retired from this pipeline ({RETIRED[model]}); use flux2-4b (Apache-2.0)")
    if lora:
        from licence_gate import adapter_sources, enforce_rows
        enforce_rows(adapter_sources(lora), Path(lora).name)
    from mflux.models.common.config import ModelConfig
    variant, factory, _ = MODELS[model]
    cfg = getattr(ModelConfig, factory)()
    if variant == "flux2":
        from mflux.models.flux2.variants import Flux2KleinEdit
        kw = {"lora_paths": [lora], "lora_scales": [lora_scale]} if lora else {}
        if txt2img:  # the edit class cannot take an empty reference list
            from mflux.models.flux2.variants import Flux2Klein
            return Flux2Klein(quantize=q, model_config=cfg, **kw)
        return Flux2KleinEdit(quantize=q, model_config=cfg, **kw)
    if variant == "qwen21":
        from mflux.models.qwen21.variants.edit.qwen_image_21_edit import QwenImage21Edit
        return QwenImage21Edit(quantize=q, model_config=cfg)
    from mflux.models.flux3.variants import Flux3KleinEdit
    return Flux3KleinEdit(quantize=q, model_config=cfg)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", choices=MODELS, required=True)
    ap.add_argument("-q", "--quantize", type=int, default=8)
    ap.add_argument("--out", required=True)
    ap.add_argument("--refs-per-char", type=int, default=2)
    ap.add_argument("--bbox", action="store_true", help="append FLUX 3 bounding boxes to two-shot prompts")
    ap.add_argument("--only", nargs="*", help="scenario ids (prefix match)")
    ap.add_argument("--steps", type=int)
    ap.add_argument("--prompts", help="coverage prompt pack (data/prompts/batch-NN.jsonl) instead of the eval set")
    ap.add_argument("--seeds", type=int, nargs="*", help="override seeds (prompt packs default 1 2; eval default from prompts.yaml)")
    ap.add_argument("--lora", help="LoRA .safetensors (FLUX.2 only); trigger words are prepended to eval prompts")
    ap.add_argument("--lora-scale", type=float, default=1.0)
    ap.add_argument("--short-prompt", action="store_true",
                    help="training-caption style: triggers + the cast's style token + scenario text, no canon/style paragraphs")
    ap.add_argument("--class-nouns", action="store_true",
                    help="short prompt triggers with class nouns, as in data-A5 captions (e.g. 'dvpnda panda')")
    ap.add_argument("--eval", help="eval scenario file (default: the cast's eval_prompts, eval/prompts.yaml)")
    ap.add_argument("--refs-per-char-zero", action="store_true", help="no reference images (LoRA-only identity)")
    a = ap.parse_args()
    if a.lora and MODELS[a.model][0] != "flux2":
        raise SystemExit("--lora is only wired for FLUX.2 klein")

    ev = yaml.safe_load(Path(a.eval or CAST.eval_prompts).read_text())
    canon, refs = CAST.canon, CAST.refs
    scen = [s for s in ev["scenarios"] if not a.only or any(s["id"].startswith(o) for o in a.only)]
    if not a.prompts:
        CAST.check_scenarios(scen)  # before the model loads
    if a.bbox and MODELS[a.model][0] != "flux3":
        raise SystemExit("--bbox is only supported by FLUX 3 Image Klein")
    steps = a.steps or MODELS[a.model][2]
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)

    t = time.time()
    model = load(a.model, a.quantize, a.lora, a.lora_scale, txt2img=a.refs_per_char_zero)
    print(f"[gen] load_s: {time.time() - t:.1f}", flush=True)

    if a.prompts:  # dataset fill mode: prompt text and refs come from the pack, no eval scoring
        pack = [json.loads(l) for l in open(ROOT / a.prompts if not Path(a.prompts).is_absolute() else a.prompts)]
        jobs = [({"id": p["id"], "char": p["char"], "_prompt": p["prompt"], "_refs": p["refs"]}, seed)
                for p in pack for seed in (a.seeds or [1, 2])]
    else:
        jobs = [(s, seed) for s in scen for seed in (a.seeds or ev["seeds"])]
    for i, (sc, seed) in enumerate(jobs, 1):
        if "_prompt" in sc:
            r = [str(CAST.refs_dir / f"{x}.png") for x in sc["_refs"]]
            prompt = sc["_prompt"]
        else:
            prompt, r = eval_prompt(sc, canon, refs, a)
        reset_peak()
        t = time.time()
        kw = {"num_inference_steps": steps} if steps else {}
        ref_kw = {} if a.refs_per_char_zero else {"image_paths": r}
        img = model.generate_image(seed=seed, prompt=prompt, **ref_kw,
                                   width=ev["size"], height=ev["size"], **kw)
        dt_s = time.time() - t
        stem = f"{sc['id']}__s{seed}"
        key = "cell" if "_prompt" in sc else "scenario"
        meta = {key: sc["id"], "kind": "fill" if "_prompt" in sc else "eval", "source": f"local-{a.model}-q{a.quantize}",
                **({"eval_file": str(Path(a.eval).resolve())} if a.eval else {}),  # score.py reads the same scenarios
                "pack": a.prompts, "char": sc["char"], "seed": seed, "model": a.model, "q": a.quantize,
                "steps": steps, "refs": [Path(x).name for x in r], "bbox": bool(a.bbox and sc.get("bbox")),
                "short_prompt": a.short_prompt, "class_nouns": a.class_nouns, "lora": a.lora, "lora_scale": a.lora_scale if a.lora else None,
                "prompt": prompt, "image_s": round(dt_s, 2), "mlx_peak_gb": round(peak_gb(), 2)}
        (out / f"{stem}.json").write_text(json.dumps(meta, indent=2))
        img.image.save(out / f"{stem}.png")
        print(f"[gen] image {i}/{len(jobs)} {sc['id']} seed={seed} image_s: {dt_s:.2f} "
              f"mlx_peak_gb: {meta['mlx_peak_gb']}", flush=True)


if __name__ == "__main__":
    main()
