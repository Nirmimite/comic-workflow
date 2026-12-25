#!/usr/bin/env python
"""Stage the eval dataset (Anuj: "Full set, private"; made public 2026-12-22: "public") into a fresh runs/hf-eval-staging-<time>-<random>/ (git-ignored), keeping repo-
relative paths so every label's image path resolves inside the dataset.

  stage_hf_eval.py            # copy + MANIFEST.jsonl (path, bytes, sha256, why) + size summary
  stage_hf_eval.py --paper PDF            # also stage the report PDF (built in the private paper repo) as paper/
  stage_hf_eval.py --paper PDF --upload   # then create the dataset repo nirmimite/dpvd-eval (new repos start private) and upload the folder

Contents: label files (notes/figures/*.jsonl; claude-visual vs Anuj's verbatim calls), every image a label points to,
the loop.jsonl of each labelled run (judge verdicts, prompts) and its start image, blind sheets + blind keys, layer
manifests with their plates and layer sources, eval prompts and scores, reference crops, instruction queues.
"""
import argparse
import glob
import hashlib
import json
import os
import re
import shutil
import tempfile
import time
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = None  # a fresh, atomically created folder per invocation (main); never reused (Codex 2026-12-19)
REPO = "nirmimite/dpvd-eval"
PAPER = "paper/dpvd-local-comic-art.pdf"
TEXT = {".json", ".jsonl", ".md", ".txt", ".yaml", ".sh", ".log"}
# absolute checkout paths (any machine, any earlier location of the repo) stripped from staged text records
LOCAL_PREFIX = re.compile(rb"(?:/Users|/home)/[^\"\s]*?/comic-workflow/")


def rel(p):
    p = str(p)
    return p.split("comic-workflow/", 1)[-1] if "comic-workflow/" in p else p


def pdf_streams(data):
    """Inflated contents of every Flate stream in a PDF (paths can hide there from a raw byte scan). Each `stream`
    keyword with any end-of-line is tried; the decompressor stops at the end of the zlib data, so the delimiter
    before `endstream` does not matter."""
    out = []
    for m in re.finditer(rb"stream(?:\r\n|\r|\n)", data):
        try:
            out.append(zlib.decompressobj().decompress(data[m.end():]))
        except zlib.error:
            pass
    return out


def is_pdf(data):
    """Structural sanity check, not a full parser (the input is the author's own pdflatex build): PDF header, a
    trailer whose startxref offset lands on a cross-reference table or an indirect object, and a document catalog."""
    m = re.search(rb"startxref\s+(\d+)\s+%%EOF\s*$", data[-1024:])
    if data[:5] != b"%PDF-" or not m:
        return False
    at = data[int(m.group(1)):]
    if not (at.startswith(b"xref") or re.match(rb"\d+\s+\d+\s+obj\b", at)):
        return False
    cat = re.compile(rb"/Type\s*/Catalog")  # the catalog may sit in a compressed object stream
    return bool(cat.search(data) or any(map(cat.search, pdf_streams(data))))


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
                "runs/layers/**/*unblinded.png", "runs/paper-blind/blind-key.json", "runs/paper-blind/items.json",
                "runs/paper-blind/img/*.png"):
        for f in glob.glob(str(ROOT / pat), recursive=True):
            add(f, "blind sheet / key")
    for f in glob.glob(str(ROOT / "runs/layers/**/*__layers.json"), recursive=True):
        add(f, "layer manifest")
        walk_paths(json.load(open(f)), "layer manifest reference")
    for f in glob.glob(str(ROOT / "runs/layers/**/held-for-review*.png"), recursive=True):
        add(f, "held-for-review image")
    # 7-seed LoRA sweep (2026-12-23, scripts/queue_paper_seeds.sh): every image + sidecar, scores and run summary.
    # config.json and stdout.log stay out (machine paths and environment details); the queue log is sanitized below.
    for d in sorted(glob.glob(str(ROOT / "runs/*-paper-*-s7"))):
        for f in sorted(glob.glob(f"{d}/out/*__s*.png")) + sorted(glob.glob(f"{d}/out/*__s*.json")):
            add(f, "7-seed sweep output")
        for name in ("scores.jsonl", "scores_summary.json", "summary.json"):
            add(f"{d}/{name}", "7-seed sweep scores / summary")
    add(ROOT / "runs/queue-paper-seeds.log", "7-seed sweep queue log")
    for f in [str(ROOT / "notes/figures/paper-seeds.json")] + glob.glob(str(ROOT / "notes/figures/paper-determinism/*.json")):
        add(f, "7-seed sweep analysis / determinism check")
    for f in ("eval/prompts.yaml", "eval/prompts.v1.yaml", "eval/results.jsonl"):
        add(ROOT / f, "eval prompts / scores")
    for f in glob.glob(str(ROOT / "data/refs/*.png")):
        add(f, "reference crop")
    for f in glob.glob(str(ROOT / "scripts/queue_*.sh")) + [str(ROOT / "scripts/run_layer_chain.py")]:
        add(f, "instruction queue")
    return want


README = """---
license: cc-by-nc-4.0
tags: [comics, image-editing, evaluation, ai-labels]
---
# dpvd-eval

Evaluation material for local comic generation and editing experiments (*Dev Panda & Vibe Dragon*). Files keep the
paths of the comic-workflow repo (github.com/Nirmimite/comic-workflow), so the image path in every label row resolves
inside this dataset. Absolute paths inside JSON records were made repo-relative when staged.

**Where the images come from:** local models (FLUX.2 klein 4B + a LoRA trained partly on third-party generator
outputs, and FLUX 3 Klein); `data/refs/` are crops of the published comics. The training set's per-image provenance is
`data/train-manifests/train-data-A6-provenance.jsonl` in the comic-workflow repo (the LoRAs and training images are not
distributed; see the report's limitations); consult each source's provider terms.

**Not for training.** Many images here are outputs of FLUX 3 Image Klein, of LoRAs trained on restricted generator
outputs, or crops of AI-made comic art. Do not use them to train or improve image models.

## Label provenance
- `labeller` starting with `claude-visual`: labels by Claude from contact sheets/crops, NOT human labels. Blinding is
  stated per file (several are partial: the labeller had seen some images before).
- `*-anuj.jsonl`: the author's own words, verbatim, at the scope given (sheet-level, not per image), except
  `paper-blind-anuj.jsonl`: the author's per-image blind labels of 64 sweep images (10 initial verdicts
  recorded before Claude's labels existed, with later check edits on three of those images; 54 reviewed starting from Claude's `paper-blind-claude.jsonl`; provenance per row and in
  `paper-blind-results.md`; blind ids map to sweep images through `runs/paper-blind/blind-key.json`).
- Judge verdicts (`judge_pass`, loop.jsonl `pass`) come from Qwen3-VL-8B-Instruct-4bit unless a file says otherwise.

## Layout
- `notes/figures/*.jsonl` label files; `notes/figures/*.md` result tables; `notes/figures/loop-trial4-heldout.txt`.
- `runs/loop-trial{3,4,5}/`, `runs/val-2b/`, `runs/move-exp/`: edit-loop candidates, loop.jsonl (prompts, judge).
- `runs/layers/`: layered-panel experiments: blind sheets + `blind-key.json`, `*__layers.json` manifests with their
  plates and RGBA layer sources (recompose exactly with `iterate.recompose`).
- `eval/prompts*.yaml`, `eval/results.jsonl`: Stage-0 scenarios and scores. `data/refs/`: reference crops.
- `runs/*-paper-*-s7/`: the 7-seed LoRA sweep (A4/A5/A6 with and without references, and two no-LoRA controls;
  16 scenarios x seeds 1 2 3 4 5 7 42 = 112 images per run): images, sidecars (prompt, seed, model, LoRA, timing),
  `scores.jsonl`, `scores_summary.json`, `summary.json` (wall time, memory peaks). Analysis:
  `notes/figures/paper-seeds.{md,json}`; rerun check: `notes/figures/paper-determinism/`; queue log with input
  sha256s: `runs/queue-paper-seeds.log`. Scores are automatic (DINOv2/CLIP/Lab), not labels.
- `scripts/queue_*.sh`: the exact instruction lists and commands.
{paper_line}- `MANIFEST.jsonl`: path, bytes, sha256 (of the staged file), why each file is included.

## Licence and terms
- **Licence** for the author's licensable contributions (labels, scores, notes, records{paper_lic}): CC BY-NC 4.0.
  Scripts are Apache-2.0 in the comic-workflow repo.
- **Image sources.** Consult the applicable provider terms for each image source. FLUX 3 Image Klein outputs
  (two-shots, background plates) are covered by its FLUX Kommunity License. Section 4(a) of its FLUX Kommunity License (https://huggingface.co/black-forest-labs/flux-3-image-klein/blob/3b767ff9b5261d71645e2ec49d87d298d955238d/LICENSE.md) restricts commercial or production use of data produced
  by the model, subject to the Qualifying User exception in section 2(a) and the conditions in section 2(e). Section
  4(b) prohibits using the model, its derivatives, or their outputs or results to improve another AI model that
  performs any function similar to a FLUX Model or derivative; this also applies to non-commercial training.
  FLUX.2 klein 4B is Apache-2.0; the dpvd LoRAs used in many runs are withheld (see above).
- **Characters.** Dev Panda and Vibe Dragon are the author's characters. Any separate character permissions must be obtained from the
  relevant rights holder. Not legal advice.
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--upload", action="store_true")
    ap.add_argument("--paper", type=Path, help="report PDF, staged as " + PAPER)
    a = ap.parse_args()
    if a.upload and not a.paper:
        raise SystemExit("--upload needs --paper: the card lists the report PDF")
    global OUT
    (ROOT / "runs").mkdir(exist_ok=True)  # git-ignored; absent on a clean checkout
    OUT = Path(tempfile.mkdtemp(prefix=f"hf-eval-staging-{time.strftime('%Y%m%d-%H%M%S')}-", dir=ROOT / "runs"))
    want = collect()
    rows = []
    src_of = {p: ROOT / p for p in want}
    if a.paper:
        pdf = a.paper.read_bytes()  # no PDF library here: check header, catalog and trailer
        if not is_pdf(pdf):
            raise SystemExit(f"--paper is not a PDF: {a.paper}")
        want[PAPER] = "technical report"
        src_of[PAPER] = a.paper.resolve()
    for p, why in sorted(want.items()):
        src, dst = src_of[p], OUT / p
        dst.parent.mkdir(parents=True, exist_ok=True)
        data = src.read_bytes()
        if src.suffix in TEXT and p != PAPER:  # records written with absolute paths become repo-relative (never the PDF)
            data = LOCAL_PREFIX.sub(b"", data)
        dst.write_bytes(data)
        shutil.copystat(src, dst)
        h = hashlib.sha256(data).hexdigest()
        if hashlib.sha256(dst.read_bytes()).hexdigest() != h:  # check the staged bytes
            raise SystemExit(f"staged copy differs: {p}")
        if not p.endswith(".png") and (b"/Users/" in data or b"/home/" in data):  # every non-image file, not just TEXT
            raise SystemExit(f"absolute home path left in {p}")
        if p == PAPER and any(b"/Users/" in s or b"/home/" in s for s in pdf_streams(data)):  # inside compressed objects
            raise SystemExit(f"absolute home path inside a compressed stream of {p}")
        rows.append({"path": p, "bytes": len(data), "sha256": h, "why": why})
    (OUT / "MANIFEST.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    staged_pdf = PAPER in want
    (OUT / "README.md").write_text(README.replace("{paper_line}", f"- [`{PAPER}`]({PAPER}): the technical report on these experiments (also to be posted on SSRN).\n" if staged_pdf else "")
                                     .replace("{paper_lic}", " and the report PDF" if staged_pdf else ""))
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
        api.create_repo(REPO, repo_type="dataset", private=True, exist_ok=True)  # new repos start private
        api.upload_large_folder(repo_id=REPO, repo_type="dataset", folder_path=str(OUT))  # visibility unchanged
        info = api.dataset_info(REPO, files_metadata=False)
        print("uploaded:", REPO, "private =", info.private, "files =", len(info.siblings))


if __name__ == "__main__":
    os.chdir(ROOT)
    main()
