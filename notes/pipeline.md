# Pipeline map: what runs, in what order, where results land

GPU jobs run strictly one at a time (24 GB cannot hold two models). CPU/network jobs run alongside.

## GPU line (each queue waits for the previous one)
1. `scripts/queue_stage1.sh`: FLUX.2 klein 4B q8 refs → FLUX 3 q8 refs → FLUX 3 q8 + bounding boxes (two-shots)
2. `scripts/queue_stage1b.sh`: Qwen-Image-2.1 q4 refs
3. `scripts/queue_stage2.sh`: local dataset fill, FLUX 3 on prompt pack batch-01 (15 cells × 2 seeds) → `data/incoming/flux/`
4. `scripts/queue_stage2b.sh`: FLUX 3 edit strips bubbles/text from 43 published crops → `data/crops_clean/` (resumable, 3 tries)
5. `scripts/queue_stage3_smoke.sh`: LoRA training feasibility, FLUX.2 klein base 4B, 512², r16, q8, grad-ckpt, low-RAM (needs base 4B download)
6. `scripts/queue_9b_last.sh`: FLUX.2 klein 9B q6 refs, whenever its download finishes

## Alongside
- `scripts/fetch.sh` chain: base 4B → 9B (Xet on, RAM buffer capped at 1 GB, only the files mflux loads)
- `scripts/watch_results.sh`: every 2 min, scores finished eval runs (`eval/score.py`, CPU) and syncs download logs

## Where everything is recorded
| What | Files | Trackio project |
|---|---|---|
| Every GPU run: config, stdout, per-step/per-image metrics, system memory/swap/GPU every 2 s, summary, pip freeze | `runs/<id>/` + `runs/index.jsonl` | `dpvd-baselines`, `dpvd-data`, `dpvd-lora` |
| Generated images + prompt/seed/refs/timing JSON | `runs/<id>/out|fill/` | `samples` media in the run |
| Automatic scores (identity margin, two-shot placement, tone, chroma) | `runs/<id>/scores*.json*`, `eval/results.jsonl` | `dpvd-scores` |
| Downloads (Xet bytes, disk, bandwidth, attempts, errors) | `runs/fetch.log`, `runs/downloads.jsonl` | `dpvd-downloads` |
| Crops from published comics (source, box, hash, canon notes) | `data/crops/manifest.jsonl`, cleaned copies with edit metadata in `data/crops_clean/` | `dpvd-data` |
| Decisions, failures, lessons | `notes/journal.md` | — |

Dashboard: `~/.venvs/comic-workflow/bin/trackio show` → http://127.0.0.1:7860. Trackio's own store: `~/.cache/huggingface/trackio`.

- Results browser: `python scripts/build_gallery.py` -> `gallery/index.html` (serve the project root: `python -m http.server 8765 --bind 127.0.0.1`, open /gallery/). Rebuild after every scored run.
- Teacher data: `openrouter_gen.py` (ledger-capped) -> `intake_cells.py` -> review at http://127.0.0.1:8766 (`review_server.py`) -> `review_server.py --commit` -> manifest.
