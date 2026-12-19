#!/usr/bin/env python
"""Stage the private eval dataset (Anuj: "Full set, private") into a fresh runs/hf-eval-staging-<time>-<random>/ (git-ignored), keeping repo-
relative paths so every label's image path resolves inside the dataset.

  stage_hf_eval.py            # copy + MANIFEST.jsonl (path, bytes, sha256, why) + size summary
  stage_hf_eval.py --upload   # then create the PRIVATE dataset repo nirmimite/dpvd-eval and upload the folder

Contents: label files (notes/figures/*.jsonl; claude-visual vs Anuj's verbatim calls), every image a label points to,
the loop.jsonl of each labelled run (judge verdicts, prompts) and its start image, blind sheets + blind keys, layer
manifests with their plates and layer sources, eval prompts and scores, reference crops, instruction queues.
"""
import argparse
import glob
import hashlib
import json
import os
import shutil
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = None  # a fresh, atomically created folder per invocation (main); never reused (Codex 2026-12-19)
REPO = "nirmimite/dpvd-eval"


def rel(p):
    p = str(p)
    return p.split("comic-workflow/", 1)[-1] if "comic-workflow/" in p else p


def collect():
    want = {}

    def add(p, why):
        p = rel(p)
        if (ROOT / p).is_file() and p not in want:
            want[p] = why

    def walk_paths(obj, why):
        if isinstance(obj, dict):
            for v in obj.values():
                walk_paths(v, why)
        elif isinstance(obj, list):
            for v in obj:
                walk_paths(v, why)
        elif isinstance(obj, str) and obj.endswith((".png", ".json")) and "/" in obj:
            add(obj, why)

    labels = sorted(glob.glob(str(ROOT / "notes/figures/*.jsonl")))
    run_dirs = set()
    for f in labels:
        add(f, "label file")
        for line in open(f):
            try:
                r = json.loads(line)
            except json.JSONDecodeError:
                continue
            for v in r.values():
                if isinstance(v, str) and v.endswith(".png") and (ROOT / rel(v)).is_file():
                    add(v, f"labelled image ({Path(f).name})")
                    run_dirs.add((ROOT / rel(v)).parent)
    for f in glob.glob(str(ROOT / "notes/figures/*.md")) + glob.glob(str(ROOT / "notes/figures/*.txt")):
        add(f, "result table / instruction list")
    for d in sorted(run_dirs):
        for name in ("loop.jsonl", "blind-key.json", "chain.json"):
            if (d / name).is_file():
                add(d / name, "run log / blind key")
        lj = d / "loop.jsonl"
        if lj.is_file():
            for line in open(lj):
                try:
                    e = json.loads(line)
                except json.JSONDecodeError:
                    continue
                for k in ("start", "image", "src"):
                    if isinstance(e.get(k), str) and e[k].endswith(".png") and e.get("event") in ("start", "config", None):
                        add(e[k], "start image")
                if e.get("event") in ("start", "config"):
                    walk_paths(e, "start / config reference")
    for pat in ("runs/layers/**/blind-key.json", "runs/layers/**/blind*.png", "runs/layers/**/*-sheet*.png",
                "runs/layers/**/*unblinded.png"):
        for f in glob.glob(str(ROOT / pat), recursive=True):
            add(f, "blind sheet / key")
    for f in glob.glob(str(ROOT / "runs/layers/**/*__layers.json"), recursive=True):
        add(f, "layer manifest")
        walk_paths(json.load(open(f)), "layer manifest reference")
    for f in glob.glob(str(ROOT / "runs/layers/**/held-for-review*.png"), recursive=True):
        add(f, "held-for-review image")
    for f in ("eval/prompts.yaml", "eval/prompts.v1.yaml", "eval/results.jsonl"):
        add(ROOT / f, "eval prompts / scores")
    for f in glob.glob(str(ROOT / "data/refs/*.png")):
        add(f, "reference crop")
    for f in glob.glob(str(ROOT / "scripts/queue_*.sh")) + [str(ROOT / "scripts/run_layer_chain.py")]:
        add(f, "instruction queue")
    return want


README = """---
license: other
private: true
tags: [comics, image-editing, evaluation, human-labels]
---
# dpvd-eval (private)

Evaluation material for local comic generation/editing experiments (Dev Panda & Vibe Dragon). Files keep the paths of
the private `comic-workflow` repo, so the image path in every label row resolves inside this dataset.

**Why private:** the images come from local models (FLUX.2 klein 4B + a LoRA trained partly on ChatGPT/Gemini/OpenRouter
teacher images, and FLUX 3 Klein), and `data/refs/` are crops of published comic pages made with ChatGPT. Do not
publish or use to train competing models.

## Label provenance
- `labeller` starting with `claude-visual`: labels by Claude from contact sheets/crops, NOT human labels. Blinding is
  stated per file (several are partial: the labeller had seen some images before).
- `*-anuj.jsonl`: Anuj's own words, verbatim, at the scope he gave them (sheet-level, not per image).
- Judge verdicts (`judge_pass`, loop.jsonl `pass`) come from Qwen3-VL-8B-Instruct-4bit unless a file says otherwise.

## Layout
- `notes/figures/*.jsonl` label files; `notes/figures/*.md` result tables; `notes/figures/loop-trial4-heldout.txt`.
- `runs/loop-trial{3,4,5}/`, `runs/val-2b/`, `runs/move-exp/`: edit-loop candidates, loop.jsonl (prompts, judge).
- `runs/layers/`: layered-panel experiments: blind sheets + `blind-key.json`, `*__layers.json` manifests with their
  plates and RGBA layer sources (recompose exactly with `iterate.recompose`).
- `eval/prompts*.yaml`, `eval/results.jsonl`: Stage-0 scenarios and scores. `data/refs/`: reference crops.
- `scripts/queue_*.sh`: the exact instruction lists and commands.
- `MANIFEST.jsonl`: path, bytes, sha256, why each file is included.
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--upload", action="store_true")
    a = ap.parse_args()
    global OUT
    (ROOT / "runs").mkdir(exist_ok=True)  # git-ignored; absent on a clean checkout
    OUT = Path(tempfile.mkdtemp(prefix=f"hf-eval-staging-{time.strftime('%Y%m%d-%H%M%S')}-", dir=ROOT / "runs"))
    want = collect()
    rows = []
    for p, why in sorted(want.items()):
        src, dst = ROOT / p, OUT / p
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        h = hashlib.sha256(src.read_bytes()).hexdigest()
        if hashlib.sha256(dst.read_bytes()).hexdigest() != h:  # check the staged bytes, not only the source
            raise SystemExit(f"staged copy differs from source: {p}")
        rows.append({"path": p, "bytes": src.stat().st_size, "sha256": h, "why": why})
    (OUT / "MANIFEST.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    (OUT / "README.md").write_text(README)
    staged = {str(f.relative_to(OUT)) for f in OUT.rglob("*") if f.is_file()}
    expected = {r["path"] for r in rows} | {"README.md", "MANIFEST.jsonl"}
    if staged != expected:  # exact inventory: nothing extra, nothing missing
        raise SystemExit(f"staging inventory mismatch: extra {sorted(staged - expected)[:5]}, missing {sorted(expected - staged)[:5]}")
    by = {}
    for r in rows:
        k = r["why"].split(" (")[0]
        n, b = by.get(k, (0, 0))
        by[k] = (n + 1, b + r["bytes"])
    for k, (n, b) in sorted(by.items(), key=lambda x: -x[1][1]):
        print(f"{k:32s} {n:5d} files {b / 1e6:9.1f} MB")
    print(f"{'TOTAL':32s} {len(rows):5d} files {sum(r['bytes'] for r in rows) / 1e6:9.1f} MB  -> {OUT}")
    if a.upload:
        from huggingface_hub import HfApi
        api = HfApi()
        api.create_repo(REPO, repo_type="dataset", private=True, exist_ok=True)
        info = api.dataset_info(REPO)
        if not info.private:
            raise SystemExit(f"{REPO} is not private; refusing to upload")
        api.upload_large_folder(repo_id=REPO, repo_type="dataset", folder_path=str(OUT), private=True)
        info = api.dataset_info(REPO, files_metadata=False)
        print("uploaded:", REPO, "private =", info.private, "files =", len(info.siblings))


if __name__ == "__main__":
    os.chdir(ROOT)
    main()
