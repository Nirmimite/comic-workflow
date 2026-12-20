# scripts/

Run everything with the venv interpreter from the repo root, through `scripts/run.py` for telemetry
(`run.py --project P --name N -- <command>`). Machine paths live in `paths.py` (`DPVD_PYTHON`, `DPVD_COMIC_REPO`).
Each script's docstring has its full usage and options; descriptions below are its first sentence. The guide is `docs/GUIDE.md`.

**Main entry points** (full sequence in `docs/GUIDE.md` §8):
- `make_layered.py SPEC --out DIR [--steps target,green,pick,plates,compose,check,sheet] [--only ID]`: layered panels
- `label_sheet_layers.py SPEC DIR`: neutral label sheets to label before the pick
- `export_episode.py SPEC EPISODE_DIR [--preflight-only] [--no-generate] [--out DIR] [--use ID=MANIFEST ...]`: into the comic repo
- `iterate.py --start PNG [--layers MANIFEST] --instruct TEXT --chars panda [--chars dragon] --out DIR [--move-method auto]`: edit loop
- `make_panel.py SPEC --out DIR`: single panels without layers
- `run.py --project P --name N -- <command>`: telemetry wrapper for any of the above

## Telemetry

| Script | Purpose |
|---|---|
| `run.py` | Telemetry wrapper: run any command (mflux generate/train, benchmarks) |
| `train_loss.py` | mflux-train writes per-step loss only inside checkpoint zips (<step>_loss.json), not to stdout, so run.py cannot see it. |
| `sync_downloads.py` | Parse runs/fetch.log into runs/downloads.jsonl and the Trackio project `dpvd-downloads` (one Trackio run per repo: MB received over Xet, disk MB, bandwidth, attempts, done/failed). |

## Eval and scoring

| Script | Purpose |
|---|---|
| `gen_batch.py` | Generate the held-out eval set (eval/prompts.yaml) |
| `sheet_compare.py` | Side-by-side eval sheet: sheet_compare.py SEED OUT.png LABEL=RUN_GLOB [LABEL=RUN_GLOB ...] (one column per run). |
| `build_gallery.py` | Static, offline HTML browser for everything the eval has produced: gallery/index.html. |
| `assemble_page.py` | Draft 2x2 page from chosen panel images (no balloons/lettering; the real compositor adds those), plus a side-by-side with the published original. |

## Data (Stage 2)

| Script | Purpose |
|---|---|
| `extract_crops.py` | Cut character crops and two-shot panels from the published comics (Stage 2 decomposition). |
| `cleanup_crops.py` | Text/bubble removal pass over data/crops (Stage 2). |
| `make_prompts.py` | Turn data/coverage.yaml cells into a prompt pack for Nano Banana / Codex / local FLUX. |
| `make_batch05.py` | Batch-05 OpenRouter pack (budget raised to $5 total by Anuj, 2026-12-13). |
| `make_codex_pack.py` | Write the Codex batch-04 prompt pack: data/prompts/codex/batch-04.jsonl (job meta, read by intake_cells.py) |
| `openrouter_gen.py` | Teacher-model data via the OpenRouter Images API (POST /api/v1/images), with a hard dollar cap. |
| `intake_cells.py` | Cut teacher-model sheets into cells, clean them up, and queue every cell for human approval. |
| `review_server.py` | Local click-through approval for teacher-model cells (data/incoming/cells/**). |
| `vlm_audit.py` | Automatic anatomy/canon/prop check of training images with a vision LLM via OpenRouter chat completions. |
| `build_data_A5.py` | Build train/data-A5 from data-A4 (approved Anuj, 2026-12-14); `--captions/--dst/--log` build A6 from the corrected sources. |
| `fix_caption_sources.py` | Correct the A4 caption records' `source` by content hash (123/365 named the wrong teacher cell). |
| `a4_prop_captions.py` | Reproduce the A4 prop-caption rule (`--verify`: 365/365) and recompute it on the true sources. |
| `dataset_provenance.py` | Per-image provenance of a training build (origin, model, route, approval, caption, drop reason). |

## LoRA training (Stage 3)

| Script | Purpose |
|---|---|
| `preview_guidance_probe.py` | Re-render training previews from the undistilled Base 4B + a LoRA at several CFG guidance values. |

## Generation

| Script | Purpose |
|---|---|
| `make_panel.py` | Production panel generator: text-free panel art for the existing compositor. |
| `outpaint_panel.py` | Make balloon room in a finished panel: shrink it, anchor it away from the balloon area, and let the FLUX.2 klein 4B edit model continue the background into the empty paper. |
| `tone_match.py` | Darken a panel's graphite tone toward the published art: a gamma curve on Lab lightness, with the paper range protected, gamma chosen per image to minimise eval/score.py's tone_dist against the reference crops (data/refs). |

## Local judge

| Script | Purpose |
|---|---|
| `judge.py` | Local judge: a small vision-language model on MLX (mlx-vlm) |
| `judge_context.py` | Why did visible_change say yes inside the loop but no in isolation (same bytes)? Replays the loop's call sequence for the sleepy candidates and asks the compare after each prefix of it. |
| `judge_repeat.py` | Is the judge repeatable? Same inputs, same question, N fresh calls (and once with a fresh model load). |
| `judge_table.py` | Markdown table of the local-judge bake-off (data/judge/*.summary.json). |
| `calibrate_canon_judge.py` | Calibrate the v3 canon questions (notes/plan-layered-pick-v3.md) |

## Edit loop

| Script | Purpose |
|---|---|
| `iterate.py` | Iterative panel refinement: each instruction becomes an action + a check; editor = FLUX.2 klein 4B + A5 LoRA (edit mode), checker = the local judge; layout ops on layered panels are exact layer moves (`--move-method auto`). |
| `region_diff.py` | Outside-region change metrics for edit-loop candidates (plan-loop-fixes.md fix 1, Codex review 2026-12-14). |
| `noop_metric.py` | In-region change metric for no-op edit detection (plan-loop-fixes-2.md issue 2, Codex review 2026-12-15). |
| `edit_calibrate.py` | Offline calibration of the expression-edit check (plan-loop-fixes-2.md issue 2, Codex review 2026-12-15). |
| `turn_calibrate.py` | Offline calibration of the turn check (plan-loop-fixes-2.md issue 3, Codex review 2026-12-15). |
| `turn_other_calibrate.py` | other_change for turns on a context crop (character box + 0.15) |
| `loop_metrics.py` | Instruction- and candidate-level metrics of a loop trial against visual labels. |
| `loop_table.py` | Pass-rate table for loop trials: runs/<trial>/*/loop.jsonl -> markdown (per instruction and per action kind). |
| `carry_labels.py` | Reuse visual labels for byte-identical candidate images (same seed + same code path -> same pixels). |
| `seam_sheet.py` | Close-up contact sheet of the composite region (old ∪ new box) |

## Layered panels

| Script | Purpose |
|---|---|
| `layers.py` | Layered panels (notes/plan-layered-panels.md, Codex-reviewed 2026-12-15). |
| `layers_phase1.py` | Layered panels Phase 1 (notes/plan-layered-panels.md + Codex revision): is a layered P3 as coherent as a generated one? |
| `blind_steps.py` | Blind per-step label sheets for a move comparison (layered panels Phase 2, notes/plan-layered-panels.md). |
| `check_layer_exact.py` | Exactness check for layer-move candidates (notes/plan-layered-panels.md): each candidate must equal the pure recomposite of its placed RGBA layers (loop.jsonl tone.placed) |
| `rescore_removals.py` | Offline removal-aware re-score of Phase 3 character removals (notes/plan-layers-phase3.md "v2" item 3, Codex-reviewed). |
| `run_layer_chain.py` | Validation driver for the loop's layer route (notes/plan-layers-loop-route.md, Codex-reviewed). |

## Layered production

| Script | Purpose |
|---|---|
| `make_layered.py` | Layered production panels (notes/plan-layered-production.md + Codex revision). |
| `label_sheet_layers.py` | Neutral labelling sheet for make_layered.py runs: per panel, the target and the 4 green source images per character, no pick results (notes/plan-layered-pick-validation.md). |
| `refit_pick.py` | Recompute the current pick rules (make_layered.pick_layer) |

## Comic-repo bridge (Stage 4) and lettering

| Script | Purpose |
|---|---|
| `export_episode.py` | Stage 4 bridge (notes/plan-stage4-hookup.md + Codex revision): layered panels -> a comic-repo episode's art/. |
| `stage4_stale_review_test.py` | Stage 4 hookup, pass criterion 5 (plan Revision 4): with a pipeline contract, re-exporting an edited panel makes the artwork review stale. |
| `letter_page.py` | Letter a 2x2 page of 3:2 panels: in-art text (screens, whiteboards), stacked speech balloons and caption cards, footer. |

## Shared

| Script | Purpose |
|---|---|
| `paths.py` | Machine-specific locations, in one place. |
| `cast.py` | The cast: everything character-specific, loaded from `casts/<name>/` (`COMIC_CAST`, default `casts/dpvd`). |

Tests: `tests/test_cast.py` (CPU, no models) pins the default cast to the recorded values and checks a renamed cast.

## Data publishing

| Script | Purpose |
|---|---|
| `stage_hf_eval.py` | Stage the private eval dataset (Anuj: "Full set, private") |
| `publish_hf.py` | Upload the LoRA adapters + configs, or the A6 training set + provenance, to Hugging Face (private) and verify every file by sha256. |

## Shell scripts

`fetch.sh` (model downloads with mflux's allow patterns, `mflux_patterns.json`) and `watch_results.sh` (results
watcher) are tools. The `queue_*.sh` files are **run records**: the exact command sequences behind results in
`notes/journal.md`, kept for reproducibility. They contain machine-specific absolute paths and are not meant to be
run as-is on another machine; read them as recipes.

`queue_9b_last.sh`, `queue_A1_1320_clip.sh`, `queue_batch05.sh`, `queue_context_r2_panda_smaller.sh`, `queue_expression_detail.sh`, `queue_judge_bakeoff.sh`, `queue_layered_screen.sh`, `queue_layered_test_v3_loops.sh`, `queue_layered_validate_loops.sh`, `queue_layers_phase1.sh`, `queue_layers_phase2.sh`, `queue_layers_phase3.sh`, `queue_layers_phase3_v2.sh`, `queue_layers_s2.sh`, `queue_layers_tone_guard.sh`, `queue_loop_trial2.sh`, `queue_loop_trial3.sh`, `queue_loop_trial4.sh`, `queue_loop_trial5.sh`, `queue_move_exp.sh`, `queue_probe_caption_style.sh`, `queue_shortprompt_A1_A2.sh`, `queue_stage1.sh`, `queue_stage1b.sh`, `queue_stage2.sh`, `queue_stage2b.sh`, `queue_stage3_A0.sh`, `queue_stage3_A0eval.sh`, `queue_stage3_A1.sh`, `queue_stage3_A2.sh`, `queue_stage3_A3.sh`, `queue_stage3_A4.sh`, `queue_stage3_A5.sh`, `queue_stage3_A6.sh`, `queue_stage3_norefs.sh`, `queue_stage3_smoke.sh`, `queue_twoshots_flux3.sh`, `queue_val_2b.sh`
