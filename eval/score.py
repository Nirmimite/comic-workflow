#!/usr/bin/env python
"""Automatic scores for generated eval images (CPU only, so it never competes with mflux for the GPU).

  score.py runs/<run-id> [runs/<run-id> ...]     score specific runs
  score.py --all                                 score every run with an out/ folder

Per image (eval/prompts.yaml scenario + seed):
  id_own / id_other  mean DINOv2 cosine similarity to the own / other character's reference crops
  id_margin          id_own - id_other (higher = clearly that character; <0 = looks like the other one)
  For two-shots, each character's INTENDED region (scenario bbox) is cropped and scored separately:
  panda_* / dragon_*  and  placement_ok = both regions have a positive margin (catches swaps and hybrids).
  tone_dist          L1 distance between 32-bin lightness histograms (image vs reference art)
  chroma             mean Lab chroma (references are near-monochrome warm paper; high = off-style colour)
  clip_score         CLIPScore (Hessel et al. 2021; torchmetrics convention 100*max(cos,0)) between the image and the
                     scenario text only (not the shared canon/style boilerplate, which would swamp the 77-token window
                     and is the same for every image). Measures prompt adherence: did it draw the teapot, the pose.

Writes runs/<id>/scores.jsonl, runs/<id>/scores_summary.json, rebuilds eval/results.jsonl (under runs/.score.lock),
and logs to the Trackio project `dpvd-scores` (one Trackio run per generation run).
Human judgement (canon checklist, acceptance) is recorded separately in eval/ratings.jsonl.
"""
import argparse
import fcntl
import json
import os
import statistics as st
from functools import lru_cache
from pathlib import Path

import numpy as np
import torch
import yaml
from PIL import Image
from skimage.color import rgb2lab

import sys  # noqa: E402
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from cast import CAST  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
MODEL_ID = "facebook/dinov2-small"
CLIP_ID = "openai/clip-vit-large-patch14"
torch.set_num_threads(4)


@lru_cache(maxsize=1)
def dino():
    from transformers import AutoImageProcessor, AutoModel
    return AutoImageProcessor.from_pretrained(MODEL_ID), AutoModel.from_pretrained(MODEL_ID).eval()


@torch.no_grad()
def embed(im: Image.Image) -> np.ndarray:
    proc, model = dino()
    out = model(**proc(images=im.convert("RGB"), return_tensors="pt"))
    v = out.pooler_output[0].numpy()  # CLS token
    return v / np.linalg.norm(v)


@lru_cache(maxsize=1)
def clip():
    from transformers import CLIPModel, CLIPProcessor
    return CLIPProcessor.from_pretrained(CLIP_ID), CLIPModel.from_pretrained(CLIP_ID).eval()


@torch.no_grad()
def clip_score(im: Image.Image, text: str) -> float:
    proc, model = clip()
    x = proc(text=[text], images=im.convert("RGB"), return_tensors="pt", padding=True, truncation=True, max_length=77)
    out = model(**x)  # image_embeds / text_embeds = projected embeddings (API-stable across transformers versions)
    cos = float(torch.nn.functional.cosine_similarity(out.image_embeds, out.text_embeds)[0])
    return round(100 * max(cos, 0.0), 3)


def tone_hist(im: Image.Image) -> np.ndarray:
    lab = rgb2lab(np.asarray(im.convert("RGB").resize((256, 256))) / 255.0)
    h, _ = np.histogram(lab[..., 0], bins=32, range=(0, 100))
    return h / h.sum()


def chroma(im: Image.Image) -> float:
    lab = rgb2lab(np.asarray(im.convert("RGB").resize((256, 256))) / 255.0)
    return float(np.hypot(lab[..., 1], lab[..., 2]).mean())


@lru_cache(maxsize=1)
def references():
    refs = {c: [Image.open(CAST.refs_dir / f"{n}.png") for n in CAST.refs[c]] for c in CAST.ids}
    emb = {c: np.stack([embed(i) for i in ims]) for c, ims in refs.items()}
    tone = np.mean([tone_hist(i) for ims in refs.values() for i in ims], axis=0)
    chrom = float(np.mean([chroma(i) for ims in refs.values() for i in ims]))
    return emb, tone, chrom


def id_scores(im: Image.Image, char: str) -> dict:
    emb, _, _ = references()
    other = CAST.other(char)
    v = embed(im)
    own, oth = float((emb[char] @ v).mean()), float((emb[other] @ v).mean())
    return {"id_own": round(own, 4), "id_other": round(oth, 4), "id_margin": round(own - oth, 4)}


def crop_box(im: Image.Image, box) -> Image.Image:
    t, l, b, r = box  # FLUX 3 convention: [top, left, bottom, right] on 0-1000
    W, H = im.size
    return im.crop((int(l / 1000 * W), int(t / 1000 * H), int(r / 1000 * W), int(b / 1000 * H)))


def score_image(png: Path, scen: dict) -> dict:
    meta = json.loads(png.with_suffix(".json").read_text())
    im = Image.open(png).convert("RGB")
    _, ref_tone, ref_chroma = references()
    row = {"image": png.name, "scenario": meta["scenario"], "seed": meta["seed"], "char": meta["char"],
           "model": meta["model"], "q": meta["q"], "bbox_prompt": meta.get("bbox", False),
           "image_s": meta.get("image_s"), "mlx_peak_gb": meta.get("mlx_peak_gb"),
           "tone_dist": round(float(np.abs(tone_hist(im) - ref_tone).sum()), 4),
           "chroma": round(chroma(im) - ref_chroma, 3), "clip_score": clip_score(im, scen["text"])}
    if meta["char"] == "duo":
        for b in scen.get("bbox", []):
            s = id_scores(crop_box(im, b["bbox"]), b["id"])
            row.update({f"{b['id']}_{k}": v for k, v in s.items()})
        row["placement_ok"] = int(all(row.get(f"{c}_id_margin", -1) > 0 for c in CAST.ids))
    else:
        row.update(id_scores(im, meta["char"]))
    return row


def summarize(rows: list[dict]) -> dict:
    def med(key, sub):
        v = [r[key] for r in sub if r.get(key) is not None]
        return round(st.median(v), 4) if v else None
    single = [r for r in rows if r["char"] != "duo"]
    duo = [r for r in rows if r["char"] == "duo"]
    return {
        "n": len(rows), "model": rows[0]["model"], "q": rows[0]["q"],
        "single_id_margin_med": med("id_margin", single),
        "single_margin_pos_rate": round(sum(r["id_margin"] > 0 for r in single) / len(single), 3) if single else None,
        "duo_placement_ok_rate": round(sum(r["placement_ok"] for r in duo) / len(duo), 3) if duo else None,
        **{f"duo_{c}_margin_med": med(f"{c}_id_margin", duo) for c in CAST.ids},
        "tone_dist_med": med("tone_dist", rows), "chroma_med": med("chroma", rows),
        "clip_score_med": med("clip_score", rows),
        "image_s_med": med("image_s", rows), "mlx_peak_gb_max": max((r["mlx_peak_gb"] or 0) for r in rows),
    }


def _atomic_write(path: Path, text: str):
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    tmp.write_text(text)
    os.replace(tmp, path)


def score_run(run: Path, scen_by_id: dict, log_trackio: bool):
    out = run / "out"
    # each image is scored against the scenario file it was generated from: its sidecar's eval_file (gen_batch --eval)
    # or the cast default (Codex 2026-12-19: resolve per image, never one override for the whole run)
    files = {None: scen_by_id}

    def scenario_of(p):
        j = p.with_suffix(".json")
        if not j.exists():
            return None
        m = json.loads(j.read_text())
        f = m.get("eval_file")
        if f not in files:
            files[f] = {s["id"]: s for s in yaml.safe_load(Path(f).read_text())["scenarios"]}
        return files[f].get(m.get("scenario"))

    pairs = [(p, s) for p in sorted(out.glob("*.png")) if (s := scenario_of(p))]
    if not pairs:
        print(f"skip {run.name}: no scored outputs")
        return False
    rows = [score_image(p, s) for p, s in pairs]
    summ = {"run_id": run.name, **summarize(rows)}
    # One scorer at a time publishes: per-run files are replaced atomically and the shared index is rebuilt (not
    # appended, so re-scoring never duplicates rows) under an exclusive lock (Codex 2026-12-23).
    (ROOT / "runs").mkdir(exist_ok=True)
    with open(ROOT / "runs" / ".score.lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        _atomic_write(run / "scores.jsonl", "".join(json.dumps(r) + "\n" for r in rows))
        _atomic_write(run / "scores_summary.json", json.dumps(summ, indent=2))
        allsum = sorted((ROOT / "runs").glob("*/scores_summary.json"))
        _atomic_write(ROOT / "eval/results.jsonl", "".join(json.dumps(json.loads(x.read_text())) + "\n" for x in allsum))
    print(json.dumps(summ))
    if log_trackio:
        import trackio
        cfg = json.loads((run / "config.json").read_text()) if (run / "config.json").exists() else {}
        tr = trackio.init(project="dpvd-scores", name=run.name, config={"tags": cfg.get("tags", {}), "dino": MODEL_ID, "clip": CLIP_ID})
        for i, r in enumerate(rows):
            tr.log({k: v for k, v in r.items() if isinstance(v, (int, float)) and k not in ("seed", "q")}, step=i)
        tr.log({f"summary/{k}": v for k, v in summ.items() if isinstance(v, (int, float))})
        trackio.finish()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("runs", nargs="*")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--no-trackio", action="store_true")
    a = ap.parse_args()
    runs = [Path(r) for r in a.runs] or []
    if a.all:
        runs = sorted(p.parent for p in (ROOT / "runs").glob("*/out") if (p.parent / "summary.json").exists())
    scen_by_id = {s["id"]: s for s in yaml.safe_load(CAST.eval_prompts.read_text())["scenarios"]}
    empty = [r for r in runs if score_run(r if r.is_absolute() else ROOT / r, scen_by_id, not a.no_trackio) is False]
    if empty and not a.all:  # a named run with nothing to score is an error, not a silent skip (Codex 2026-12-19)
        raise SystemExit(f"no scored outputs in {[str(r) for r in empty]}")


if __name__ == "__main__":
    main()
