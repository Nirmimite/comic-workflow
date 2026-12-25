#!/usr/bin/env python
"""Upload the LoRA adapters and the training set to Hugging Face, then verify every uploaded file by sha256.

  publish_hf.py lora    [--repo nirmimite/dpvd-lora]     # train/loras/*.safetensors + train/configs/*.json + card
  publish_hf.py dataset [--repo nirmimite/dpvd-dataset]  # train/data-A6 (png + txt) + provenance + build log + card
  publish_hf.py {lora,dataset} --card-only               # replace README.md only (files unchanged)

Repos are created PRIVATE and stay private: this script never changes visibility (do that on the Hub, as a decision).
The cards state each image's origin and point to the applicable provider terms per image source
(data/train-manifests/train-data-A6-provenance.jsonl). The HF token comes from the logged-in CLI; it is never read here.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

LORA_CARD = """---
license: cc-by-nc-4.0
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

**A6 training data provenance.** 270 images (350 with repeats): 40 comic crops (26 from published episodes and 14 from drafts), 21 local FLUX 3 images,
and 209 images from third-party generators via OpenRouter (Hunyuan 105, Nano Banana 3 95, FLUX 3.1 5, Seedream 4),
each approved by hand. Per-image origin: the dpvd-dataset repo.

**Technical report:** the paper describing these experiments is `paper/dpvd-local-comic-art.pdf` in the dpvd-eval dataset (https://huggingface.co/datasets/nirmimite/dpvd-eval/blob/main/paper/dpvd-local-comic-art.pdf).

## Licence and terms
- **Licence** for the author's licensable contributions to the adapter weights: CC BY-NC 4.0. The training configs (`configs/`) and the training and inference scripts (comic-workflow repo) are
  Apache-2.0.
  The base model, FLUX.2 klein base 4B, is Apache-2.0.
- **Characters.** Dev Panda and Vibe Dragon are the author's characters. Any separate character permissions must be obtained from the
  relevant rights holder.
- **FLUX 3 in the training data (disclosure).** Every adapter here (A0-A6) is FLUX.2 klein 4B fine-tuned on images
  generated or edited locally with FLUX 3 Image Klein: the 40 comic crops had their lettering removed with it, and A6
  also has 21 images it generated (61 of 270 images in A6). Section 4(a) of its FLUX Kommunity License (https://huggingface.co/black-forest-labs/flux-3-image-klein/blob/3b767ff9b5261d71645e2ec49d87d298d955238d/LICENSE.md) restricts commercial or production use of data produced
  by the model, subject to the Qualifying User exception in section 2(a) and the conditions in section 2(e). Section
  4(b) prohibits using the model, its derivatives, or their outputs or results to improve another AI model that
  performs any function similar to a FLUX Model or derivative; this also applies to non-commercial training.
  Whether these adapters count as derivatives under that licence is not settled here; we disclose the provenance so
  that you can judge your use. Not legal advice.
- **Other generators.** The training data also include outputs of third-party generators (Hunyuan, Nano Banana 3,
  FLUX 3.1, Seedream). Consult the applicable provider terms for each image source; per-image origin is in the
  dpvd-dataset repo.
"""

DATASET_CARD = """---
license: cc-by-nc-4.0
tags: [comics, lora-training, image-captioning]
---
# dpvd-dataset

The A6 training set of the dpvd LoRA (FLUX.2 klein 4B): 350 PNG + caption pairs (270 images, some repeated), the
per-image provenance (`train-data-A6-provenance.jsonl`: source file, sha256, origin, generating model, route, approval,
caption, drop reason) and the build log (`captions-A6.jsonl`, including the 95 dropped images and why).

Origins of the kept images: comic crops 40 (26 from published episodes and 14 from drafts), local FLUX 3 21, Hunyuan 105, Nano Banana 3 95, FLUX 3.1 5,
Seedream 4. Check the `origin` and `model` columns before reuse.

**Technical report:** the paper describing these experiments is `paper/dpvd-local-comic-art.pdf` in the dpvd-eval dataset (https://huggingface.co/datasets/nirmimite/dpvd-eval/blob/main/paper/dpvd-local-comic-art.pdf).

## Licence and terms
- **Licence** for the author's licensable contributions (the selection, captions, provenance records, and the
  author's licensable contributions to the comic crops): CC BY-NC 4.0.
- **Characters.** Dev Panda and Vibe Dragon are the author's characters. Any separate character permissions must be obtained from the
  relevant rights holder.
- **Image sources.** Consult the applicable provider terms for each image source (`origin` and `model` columns).
  `flux3-q8-text-removal` (40 comic crops, lettering removed with FLUX 3 Image Klein) and `local-flux3-q8` (21) are
  FLUX 3 Image Klein outputs. Section 4(a) of its FLUX Kommunity License (https://huggingface.co/black-forest-labs/flux-3-image-klein/blob/3b767ff9b5261d71645e2ec49d87d298d955238d/LICENSE.md) restricts commercial or production use of data produced
  by the model, subject to the Qualifying User exception in section 2(a) and the conditions in section 2(e). Section
  4(b) prohibits using the model, its derivatives, or their outputs or results to improve another AI model that
  performs any function similar to a FLUX Model or derivative; this also applies to non-commercial training.
  The comic art itself was made with a commercial cloud image model under the author's direction. Not legal advice.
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
    ap.add_argument("--card-only", action="store_true")
    a = ap.parse_args()
    from huggingface_hub import HfApi
    api = HfApi()
    stage = ROOT / "runs" / f"hf-{a.what}-staging"
    stage.mkdir(parents=True, exist_ok=True)
    if a.what == "lora":
        repo, kind, card = a.repo or "nirmimite/dpvd-lora", "model", LORA_CARD
    else:
        repo, kind, card = a.repo or "nirmimite/dpvd-dataset", "dataset", DATASET_CARD
    (stage / "README.md").write_text(card)
    if a.card_only:
        api.upload_file(path_or_fileobj=str(stage / "README.md"), path_in_repo="README.md", repo_id=repo, repo_type=kind,
                        commit_message="Card: licence and report link")
        info = api.repo_info(repo, repo_type=kind)
        print(json.dumps({"repo": repo, "card": "updated", "private": info.private}))
        return
    if a.what == "lora":  # local files are needed only for a full upload
        local = {f"loras/{p.name}": p for p in sorted((ROOT / "train/loras").glob("*.safetensors"))}
        local |= {f"configs/{p.name}": p for p in sorted((ROOT / "train/configs").glob("*.json"))}
    else:
        local = {f"data/{p.name}": p for p in sorted((ROOT / "train/data-A6").iterdir()) if p.suffix in (".png", ".txt")}
        local["train-data-A6-provenance.jsonl"] = ROOT / "data/train-manifests/train-data-A6-provenance.jsonl"
        local["captions-A6.jsonl"] = ROOT / "data/captions-A6.jsonl"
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
