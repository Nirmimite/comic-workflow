#!/usr/bin/env python
"""Upload the LoRA adapters and the training set to Hugging Face, then verify every uploaded file by sha256.

  publish_hf.py lora    [--repo nirmimite/dpvd-lora]     # train/loras/*.safetensors + train/configs/*.json + card
  publish_hf.py dataset [--repo nirmimite/dpvd-dataset]  # train/data-A6 (png + txt) + provenance + build log + card

Repos are created PRIVATE and stay private: this script never changes visibility (do that on the Hub, as a decision).
The cards state each image's origin and that third-party generator outputs carry their providers' terms
(data/train-manifests/train-data-A6-provenance.jsonl). The HF token comes from the logged-in CLI; it is never read here.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

LORA_CARD = """---
base_model: black-forest-labs/FLUX.2-klein-base-4B
tags: [lora, mflux, flux2-klein, comics]
---
# dpvd-lora

LoRA adapters for FLUX.2 klein 4B, trained locally with mflux 0.24 (q8 base, 512², rank 16), for the
*Dev Panda & Vibe Dragon* comic. Tokens: `dpvdstyle` (style), `dvpnda panda`, `vbdrgn wingless dragon`.
Code, guide and every result: the comic-workflow repo (docs/GUIDE.md).

| file | what |
|---|---|
| `loras/A5-step0001320.safetensors` | default adapter (single-character identity 0.349 with refs / 0.352 text-only) |
| `loras/A6-step0001320.safetensors` | A5's recipe on corrected caption sources; Panda about equal, Dragon slightly lower (journal 2026-12-20) |
| `loras/A0..A4` | earlier runs of the data/caption ablation |
| `configs/` | the mflux training configs (paths relative to the repo) |

Use with the distilled FLUX.2 klein 4B in edit mode with 2 reference crops and a short caption-style prompt, e.g.
`dpvdstyle, vbdrgn wingless dragon, three-quarter view, arms crossed, no text, no speech bubbles, no logos`.

**Training data provenance.** 270 images (350 with repeats): 40 crops of the published comics, 21 local FLUX 3 images,
and 209 images from third-party generators via OpenRouter (Hunyuan 105, Nano Banana 3 95, FLUX 3.1 5, Seedream 4),
each approved by hand. Those outputs carry their providers' terms. Per-image origin: the dpvd-dataset repo.
"""

DATASET_CARD = """---
tags: [comics, lora-training, image-captioning]
---
# dpvd-dataset

The A6 training set of the dpvd LoRA (FLUX.2 klein 4B): 350 PNG + caption pairs (270 images, some repeated), the
per-image provenance (`train-data-A6-provenance.jsonl`: source file, sha256, origin, generating model, route, approval,
caption, drop reason) and the build log (`captions-A6.jsonl`, including the 95 dropped images and why).

Origins of the kept images: published comic crops 40, local FLUX 3 21, Hunyuan 105, Nano Banana 3 95, FLUX 3.1 5,
Seedream 4. Images from third-party generators carry their providers' output terms; check the `origin` column before
reuse.
"""


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def verify(api, repo, kind, local: dict):
    info = api.repo_info(repo, repo_type=kind, files_metadata=True)
    remote = {s.rfilename: (s.lfs.sha256 if s.lfs else None) for s in info.siblings}
    bad = []
    for path, src in local.items():
        if path not in remote:
            bad.append(f"missing {path}")
        elif remote[path] is not None and remote[path] != sha(src):
            bad.append(f"sha differs {path}")
    print(f"{repo}: private={info.private} files={len(remote)} checked={len(local)} problems={len(bad)}")
    if bad:
        raise SystemExit("\n".join(bad[:20]))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("what", choices=["lora", "dataset"])
    ap.add_argument("--repo")
    a = ap.parse_args()
    from huggingface_hub import HfApi
    api = HfApi()
    stage = ROOT / "runs" / f"hf-{a.what}-staging"
    stage.mkdir(parents=True, exist_ok=True)
    if a.what == "lora":
        repo, kind, card = a.repo or "nirmimite/dpvd-lora", "model", LORA_CARD
        local = {f"loras/{p.name}": p for p in sorted((ROOT / "train/loras").glob("*.safetensors"))}
        local |= {f"configs/{p.name}": p for p in sorted((ROOT / "train/configs").glob("*.json"))}
    else:
        repo, kind, card = a.repo or "nirmimite/dpvd-dataset", "dataset", DATASET_CARD
        local = {f"data/{p.name}": p for p in sorted((ROOT / "train/data-A6").iterdir()) if p.suffix in (".png", ".txt")}
        local["train-data-A6-provenance.jsonl"] = ROOT / "data/train-manifests/train-data-A6-provenance.jsonl"
        local["captions-A6.jsonl"] = ROOT / "data/captions-A6.jsonl"
    (stage / "README.md").write_text(card)
    api.create_repo(repo, repo_type=kind, private=True, exist_ok=True)
    if not api.repo_info(repo, repo_type=kind).private:
        print(f"note: {repo} is already public; uploading without changing visibility")
    for path, src in local.items():  # stage as links: no copy of 3 GB
        dst = stage / path
        dst.parent.mkdir(parents=True, exist_ok=True)
        if dst.is_symlink() or dst.exists():
            dst.unlink()
        os.symlink(Path(src).resolve(), dst)
    api.upload_large_folder(repo_id=repo, repo_type=kind, folder_path=str(stage))
    verify(api, repo, kind, local)
    print(json.dumps({"repo": repo, "files": len(local)}))


if __name__ == "__main__":
    main()
