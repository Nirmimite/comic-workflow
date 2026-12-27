# Lab journal: local models for Dev Panda & Vibe Dragon

Raw notes for the article series. Dated, honest, including failures. Numbers come from `runs/` (see `runs/index.jsonl`).

## 2026-12-12: Setup and data audit

**Machine:** Apple M5 Pro, 24 GB unified memory, macOS 27.2.1. **Stack:** Python 3.13 venv `~/.venvs/comic-workflow`, mflux 0.24.0, mlx 0.32.5, trackio 0.47.0.

**Memory reality check:** with normal apps open (browser, editors), macOS already reported 11.5 GB used, about 10 GB available, and no swap. The research reports assume about 18–19 GB is usable. That only holds after closing apps, so every run logs `mem_at_start` in its config.

**What the research missed:** none of the three reports could see the comics. Looking at them:
- The style is detailed graphite plus ink on warm paper, not flat vector. That rules out SVG character rigs. SVG stays for balloons, layout and the footer, which the existing compositor already does (integrated-grid-v1).
- 001 draws Dragon as a small baby quadruped on a cushion. 005 and 006 put him in a robe. Both break canon, so those Dragon images are excluded from training.
- On-model instances: about 18 Panda and about 13 Dragon. Below the about-25-per-character minimum for a LoRA, so we need more data.

**Telemetry:** `scripts/run.py` wraps every command. It records config, stdout, parsed loss and s/it, memory/swap/GPU every 2 s, and new sample images, and streams them to Trackio (`trackio show`, http://127.0.0.1:7860). A smoke test passed. Two bugs fixed on the way:
- images written in the last seconds of a run were missed;
- `step` is a reserved Trackio key.

**Data:** 10 reference crops were cut into `data/refs/`. Coverage grid: `data/coverage.yaml`. Prompt pack batch 1 has 15 prompts (`data/prompts/batch-01.md`), aimed at the biggest gaps: Dragon rear/back views, full body and emotional range, plus two-shots that aren't side by side.

## 2026-12-12 (later): First baseline attempt, Xet hang, FLUX 3 gating

**Xet download hang.** The first FLUX.2 klein 4B run (`runs/20261212-195908-flux2-4b-q8-dragon-fullbody`) got the small files and then stalled with 0 bytes for minutes on the big weight files. They come over HF's Xet storage (huggingface_hub 2.5.0). With `HF_HUB_DISABLE_XET=1` the same download ran at about 75 MB/s (2.2 GB in 30 s). mflux also ignored Ctrl-C: it hung joining its download threads and needed SIGKILL. Exit -15, 236 s wasted.

Fixes to `scripts/run.py`:
- children get `HF_HUB_DISABLE_XET=1` by default (`--allow-xet` turns it back on), recorded in `config.json`;
- download progress bars are no longer misread as training steps (the failed run had logged a bogus `last_step: 12` from "12/16 files");
- stall detection: no output for `--stall-timeout` seconds (default 300) raises a Trackio alert and sets `stalled: true` in the summary.

**FLUX 3 Image Klein.** Terms accepted on the HF page, but downloads still fail with "Access denied … requires approval" for the `<personal>` token. The repo reports `gated: auto`. Pending.

**mflux facts the research didn't have:**
- `mflux-generate-flux3-edit` takes 1–10 references, but has no bounding-box flag. Boxes go inside the prompt as a JSON list (`[top, left, bottom, right]`, 0–1000 grid) with `<id>` tags in the caption.
- mflux does not run BFL's prompt upsampler. That matters for memory: the research said the upsampler adds about 28 GB, and here it's simply skipped.
- `mflux-train` lists `flux3-image-klein-base` as a trainable model. The research said FLUX 3 has no Mac training path. To be tested.

**Eval set.** `eval/prompts.yaml` holds 10 held-out scenarios (3 Dragon, 3 Panda, 4 two-shots, one of them a familiar side-by-side baseline), with 2 seeds at 1024². Two-shots carry FLUX 3 boxes. `scripts/gen_batch.py` loads a model once and logs per-image time and MLX peak memory.

## 2026-12-12 (later): Getting FLUX 3 access took 5 round-trips

Gated-model access failed in three separate ways before it worked:
1. **OAuth login.** `hf auth login` (huggingface_hub 2.5) now defaults to a browser OAuth token. Downloads failed with "requires approval" even after the terms were accepted on the website.
2. **Fine-grained token without the gated scope.** `hf auth login --token` worked, but the token's only global scope was an unrelated scope.
3. **Wrong account in the browser.** `HfApi().auth_check()` gave the honest error, "you are not in the authorized list". The terms had been accepted while signed in to a different HF account.

After the terms were accepted as `<personal>`, `auth_check` passed and gated files downloaded, even though the token's scope list still shows only an unrelated scope.

**Lesson:** debug with `HfApi().whoami()` (auth type, token name, scopes) and `HfApi().auth_check(repo)`, not with `hf download` errors. `hf download` gives the same "requires approval" message for every one of these causes.

To keep the secret out of shell history and the agent transcript: `read -s T && hf auth login --token "$T" --force; unset T`.

## 2026-12-12 (later): Xet is reproducibly dead here, and two more models queued

**Xet probe.** I downloaded the largest Qwen-Image-2.1 shard with Xet on for 45 s and got 0 MB, while non-Xet downloads ran fine in parallel. That's the second hang out of two tries. Leading hypothesis: Xet's storage hosts are blocked by the agent sandbox's network rules rather than down at HF. To be confirmed from a normal terminal. The default stays `HF_HUB_DISABLE_XET=1`.

**Queued (scripts/queue_stage1b.sh), running after Stage 1:**
- FLUX.2 klein 9B at q6. Gated (49 GB repo). q8 would need roughly 9.5 GB DiT plus about 8 GB encoder on a machine with about 10–12 GB free with apps open, so I expect swap. q6 is mflux's automatic choice for 24 GB.
- Qwen-Image-2.1 at q4. Not gated, 31 GB repo, research estimate about 14 GB. Base model, default steps, guidance 1.

**Quantization differs per model** (q8 / q8 / q6 / q4), so the comparison isn't apples to apples on precision. It is apples to apples on "what fits this Mac". Note this explicitly in the article.

## 2026-12-12 (later): CORRECTION — Xet was never broken; my measurement was

The earlier "Xet hangs" and "sandbox blocks Xet" entries are **wrong**. hf_xet writes its own logs to `~/.cache/huggingface/xet/logs`. The first "stalled" download's log shows 141 successful S3 range requests, concurrency ramping 4 → 18 streams, and **about 3 GB received in 4 minutes (about 13 MB/s)** before I killed it.

Why it looked stalled: hf_xet buffers chunks in memory (on this 24 GB Mac it derives a 1.6 GB buffer with a 6.4 GB limit) and writes files late. I was measuring progress with `du` on the cache folder, which stayed flat. My 45-second "Xet probe" used the same flawed measure.

What actually went wrong at about 20:30 was the **network itself**: a non-HF speed test got 1.3 MB/s and HF's CDN about 0.3 MB/s. Plain HTTP downloads then hit read timeouts and auto-resumed.

Changes:
- Xet is back on by default (`run.py --no-xet` opts out).
- `fetch.sh` no longer kills on flat disk size. It logs Xet log bytes plus disk size every 60 s and retries only on a non-zero exit.
- Downloads use mflux's own allow patterns (`scripts/mflux_patterns.json`): **97 GB instead of 143 GB** for the four models. The repos ship duplicate single-file weights and fp8/nvfp4 variants that mflux never loads.
- About 16 GB of orphaned non-Xet `.incomplete` partials from the 4B repo stay in the cache, to clean once all markers exist.

**Article lesson:** check the tool's own logs before inventing a theory. I diagnosed "blocked by the sandbox" from two bad measurements, and the log disproved it in one grep.

## 2026-12-12 (later): MOSS-Image goes into Stage 3, not Stage 1

Checked `OpenMOSS-Team/MOSS-Image-SFT` (5B, Apache-2.0, ungated, 25.4 GB) and `lvladikov/MOSS-SFT-Distill-4step-LoRA` (Apache-2.0).
- The LoRA repo is 6.3 GB, but the actual adapter is one 567 MB rank-64 file. The rest is `_archive/checkpoints/`.
- The other 4-step adapter mflux's README names (`darask0/…`) has since been deleted from HF.
- The mflux MOSS CLI has **no reference-image input**: text, tags or a JSON layout only. So it can't join the Stage 1 "references, no training" comparison on equal terms.
- Speed per mflux's README: about 9.7 s/step at 4-bit 1024² (36 GB Mac), so the default 50 steps is about 8 min/image. A 4-step LoRA should bring that to about 40 s.

Decision (Anuj): skip a Stage 1 prompt-only MOSS run and add **MOSS-Image-Base as LoRA candidate "Run C" in Stage 3**. Why: built-in bounding-box layout plus a trained identity LoRA is a direct attack on two-shot leakage, which FLUX.2 4B has no layout control for.

## 2026-12-12 (later): Autonomous run, scoring, trainability, data decomposition

**Operating rule (Anuj):** keep going down the plan, retry failures a few times, run things one after another unless parallel work won't choke CPU/memory/GPU, and track all telemetry and results. Run order and where results live: `notes/pipeline.md`.

**Scoring (`eval/score.py`, CPU, DINOv2-small).**
- Identity margin = similarity to own refs minus similarity to the other character's refs.
- Two-shots are scored per *intended region* (scenario bbox); `placement_ok` needs both regions to be the right character.
- Validated against my eye: it flags exactly the two FLUX.2 e08 hybrids (dragon-region margins −0.27/−0.28) and passes the 6 clean two-shots.

| Run | single-char margin (median) | two-shot placement OK | median s/img | MLX peak |
|---|---|---|---|---|
| FLUX.2 klein 4B q8, refs | 0.309 | **75%** (6/8) | 36 | 12.4 GB |
| FLUX 3 Klein q8, refs | 0.293 | **100%** (8/8) | 96 | 11.2 GB |

Timings are inflated by 12–13 GB of swap, caused by apps plus Xet download buffers running at the same time. Fix: Xet buffers are now capped at 1 GB.

**Trainability (correcting the plan).** mflux 0.24's training runner (`models/common/training/runner.py`) only builds adapters for FLUX.2 klein (incl. base and edit-mode), Z-Image, ERNIE and Krea 2. FLUX 3 and MOSS raise "Flux1 training is no longer supported". `mflux-train --help` lists every model mflux knows, which is misleading. Consequences:
- a FLUX 3 LoRA and MOSS "Run C" need cloud training (ai-toolkit / KohakuMossTrainer on CUDA);
- I cancelled the 44 GB of FLUX 3 base + MOSS base downloads. Only FLUX.2 klein base 4B is fetched locally.

**Data decomposition.**
- 22 Panda and 13 Dragon on-model crops plus 8 two-shot panels from 9 comics: `data/crops/manifest.jsonl`, with source hash and box.
- Another canon break found: the **apologise draft gives Dragon round glasses**, so Dragon is excluded there too. Excluded Dragon images: 001 (baby), 005/006 (robe), apologise (glasses).
- Most crops still carry bubble edges, lettering or text on props (mugs, hoodie slogans, screens). All 43 go through a FLUX 3 "remove all text" edit pass, keeping the originals.

**Ops lessons.**
- `pkill -f PATTERN` also kills shells whose *command text* contains the pattern. That took down the base-4B waiter, whose wait loop quoted the 9B pattern.
- Queue order matters more than speed: I moved the slow 9B download/baseline behind the training smoke test so the key feasibility question isn't stuck behind a 32 GB download.

## 2026-12-12 21:53: Stage 1 done for FLUX.2 4B and FLUX 3 (with and without bounding boxes)

Two-character scenes e07–e10, 8 images per run, median scores taken over each character's intended region:

| Run | placement OK | Panda margin | Dragon margin | tone dist |
|---|---|---|---|---|
| FLUX.2 klein 4B, refs | 6/8 | 0.223 | 0.268 | 0.670 |
| FLUX 3, refs | 8/8 | 0.249 | 0.360 | 0.499 |
| FLUX 3, refs + bboxes | 8/8 | 0.264 | **0.449** | **0.473** |

- Bounding boxes don't change *whether* FLUX 3 places the characters correctly (it was already 8/8). They make each region clearly more its own character, mostly Dragon: margin +0.09.
- Speed is unchanged at about 95 s per image.
- Swap peak was 6 GB, half the earlier runs, now that the Xet RAM cap is in place.
- **Working default for two-character panels:** FLUX 3 + refs + bboxes. Visual review is still pending (eval/ratings.jsonl).

## 2026-12-12 23:27: Qwen-Image-2.1 q4 baseline

- 20/20 images, exit 0, but **slow and tight**:
  - median 251 s/image (330 s for the full-body two-shot);
  - MLX peak 22.6 GB even at q4, on a 24 GB machine;
  - swap peak 8.5 GB; wall time 94 min.
- Scores:
  - single-character identity margin median 0.353, the best of the three models;
  - two-shot placement 8/8 (Panda 0.27, Dragon 0.37);
  - **tone distance 0.735**: worst except FLUX.2. The images are lighter, looser pencil sketches on paper, not the dense graphite rendering of 002/004.
- By eye (seed 7 sheet):
  - clean, on-model anatomy; spectacles and hoodie correct; Dragon unclothed, adult;
  - e08 shoulder pat correct;
  - e09 "Panda behind Dragon" came out side-by-side, so the depth instruction was ignored;
  - e03 front-view Dragon has a cartoony wide-eyed face;
  - e10 full-body: the Panda margin is low (0.05–0.10) because the small figure scores weakly.
- Verdict: good identity, wrong rendering density, and too slow/heavy to be the daily driver on 24 GB. Keep it as a reference point, not a candidate.

## 2026-12-13 00:13: Stage 2 local fill, FLUX 3 q8 on batch-01 (15 cells × 2 seeds)

- 30/30 images in 45 min, median 87 s/image, swap peak 5.6 GB.
- Copied to `data/incoming/flux/`; contact sheet at `_sheet-s1.png`.
- By eye (seed 1):
  - **identity and style hold well.** Dragon is unclothed and adult with horns, whiskers and scales. Panda has his spectacles and hoodie. The graphite rendering is close to 002/004;
  - all 3 two-shots (handover, high five, shared laptop) are correct with no leakage.
- **The gap is camera view and strong expression, i.e. exactly the cells we need most:**
  - "dragon back-over-shoulder" came out as a profile;
  - "panda back-at-desk" came out three-quarter front;
  - "panda profile-right" came out three-quarter;
  - "dragon front laughing" is three-quarter and only smiling; "startled" reads calm.
  - The references pull the pose toward their own three-quarter views. Same finding as Stage 1: refs carry identity but anchor the viewpoint.
- Implication for the article and for Stage 3: reference-only generation can't fill the view/expression grid by itself. Those cells need Nano Banana/Codex outputs, or a LoRA that decouples identity from viewpoint.
- Possible cheap fix to test: 1 ref instead of 2, plus a stronger view phrase at the start of the prompt.

## 2026-12-13 00:29: Stage 2b text/bubble cleanup (FLUX 3 q8 edit)

- All 43 crops done in 15 min on the first try (~20 s each, swap peak 4.5 GB).
- Before/after sheet: `data/crops_clean/_before-after.png`.
- **Very good overall:**
  - bubbles, screen text, mug slogans, book spines, panel numbers and the "</>" hoodie badge are all gone;
  - backgrounds are continued plausibly;
  - character linework is preserved almost pixel for pixel;
  - the wide two-shot panels (002 r1, seamless p2) are clean too, which makes them usable as two-shot training data.
- **Edit defects to reject or fix at approval:**
  - `panda-apologise-r3-worried-front`: grew a **third ear** where the bubble edge met the head;
  - `dragon-007-p2-relaxed-3q`: the "remove text" edit also **removed the mug**, leaving an empty fist. Prop loss, not acceptable;
  - Lesson: "no text on mugs" can delete the mug. Next time say "keep every object; only blank its lettering".
- Every output's JSON has `approved: null` and is waiting for human review.

## 2026-12-13 00:34: Stage 3 smoke: **local LoRA training fits on 24 GB**

- **Setup:** FLUX.2 klein base 4B, q8, 512², rank 16 on all double and single blocks, gradient checkpointing, low-RAM, MLX cache limit 8 GB. 10 reference crops, 30 steps.
- **Result:** exit 0 in 5 min.
  - **About 3.3 s per training step**, so 1,500 steps take about 85 min.
  - Whole-system memory used peaked at 17.7 GB, with apps open; wired memory peaked at 12.1 GB and swap at 4.2 GB.
  - The adapter is 96 MB and the optimizer state 193 MB per checkpoint.
- The research reports' "unverified" question is now answered: 512² training is comfortable on an M5 Pro with 24 GB. 1024² is still untested.
- Loss averaged 0.88 over the first 5 steps and 0.70 over the last 5 (noisy; only 30 steps). The previews show the base model knows nothing of the trigger words at step 0, when it drew a sci-fi soldier. By step 30 it has already picked up the pencil-on-paper look; no identity yet, as expected.
- **Telemetry gap found and fixed:** mflux-train writes per-step loss only into the checkpoint zips (`<step>_loss.json`), not to stdout, so run.py saw no loss. `scripts/train_loss.py --follow` now polls the checkpoints and logs `train/loss` to Trackio and `runs/<id>/loss.jsonl`.

## 2026-12-13: Run A0 (provisional) started

- A joint LoRA trained only on the **40 cleaned published crops**: Panda, Dragon and two-shots.
- Left out:
  - the third-ear edit failure;
  - the Dragon whose mug was removed;
  - the off-style 001 rear Panda.
- Captions come from the crop names: trigger word, `dpvdstyle`, view, expression, "no text".
- Training: 1,200 steps, checkpoints and previews every 150 steps (3 preview prompts: Dragon, Panda, duo).
- Purpose: a floor that uses no synthetic data, to measure how much the curated fill adds later. This is not the real Run A, which waits on your approval of the dataset.

## 2026-12-13 00:47: All downloads complete; 35 GB of partials removed

- FLUX.2 klein 9B finished: 27.4 GB transferred via Xet, ~2 h 45 min in total across stalls and the pause for base-4B.
- Gotcha for the article: hub 2.x stores blobs in a **shared content-addressed store** (`~/.cache/huggingface/blobs/<xx>/<sha>`). Each repo's `blobs/` entries are only symlinks into it, so `du` of a repo folder shows a fraction of the real size (9.1 GB "for" a 35 GB model). I first suspected sparse/corrupt files; `readlink` showed the layout. Verify with `ls -laL`, not `du`.
- The killed and restarted downloads had left **35.3 GB of `.incomplete` partials** (9B 9.7, 4B 19.4, FLUX 3 5.2, Qwen 1.2). Deleted once every marker existed and no download was running.

## 2026-12-13 01:53: Run A0 training finished (provisional LoRA, 40 published crops)

- 1,200 steps in 77 min, exit 0.
  - **Memory:** peak system use 16.8 GB, wired 13.2 GB, swap 4.8 GB. Rock-solid on 24 GB.
- Loss (mean per 150 steps): 0.80 → 0.74 → 0.73 → 0.71 → 0.72 → 0.70 → 0.70 → 0.71. It **plateaus at about 0.70 after roughly 750 steps**. As expected, loss alone says little; judge checkpoints from the preview grids.
- Preview grid (`runs/<A0>/preview_grid.png`; base model, 20 steps, no reference images; columns = step 0/300/600/900/1200; rows = Dragon / Panda / duo):
  - **step 0:** the trigger words mean nothing (a photo of a man, a lamp, a collage);
  - **300:** the style lands at once (graphite on paper), but the characters are muddled (Panda in a robe, Dragon as a lizard);
  - **600–1200:** Dragon is recognisable (horns, whiskers, scales, unclothed). Panda gains spectacles and a hoodie. **The duo at step 1200 is a correct Panda and Dragon side by side, from text alone, no references.**
  - Defects: soft, low-detail rendering, a stray pendant/bead artefact on Dragon, Panda's face sometimes bear-like, and the Panda/Dragon scale in the duo inconsistent.
- So 40 real images already teach identity plus style. The open questions for the eval: does the LoRA transfer to the distilled 4B model, and does it beat references alone?
- Ops: `cp` is aliased to `cp -iv` in the interactive shell profile, and it hung a background command waiting on an overwrite prompt. Scripts now use `/bin/cp -f`. `train_loss.py --follow` crashed on a checkpoint zip that was still being written; it now skips unreadable zips.

## 2026-12-13 01:58: A0 LoRA on distilled FLUX.2 klein 4B + references: eval

The LoRA was trained on **base** 4B and applied to the **distilled** 4B (4 steps), at scale 1.0. **It transfers.** Same eval set and seeds as Stage 1:

| Run | single margin | two-shot OK | Panda | Dragon | tone dist | s/img |
|---|---|---|---|---|---|---|
| FLUX.2 4B + refs (no LoRA) | 0.309 | 6/8 | 0.223 | 0.268 | 0.846 | 36* |
| **FLUX.2 4B + refs + A0 LoRA** | **0.324** | 6/8 | 0.190 | **0.360** | **0.606** | **16.7** |
| FLUX 3 + refs + bbox | — | 8/8 | 0.264 | 0.449 | 0.473 | 95 |

\*The 36 s was measured under 13 GB of swap. Today's 16.7 s was measured under 4.5 GB, so speed is **not** comparable yet; re-bench both cleanly.

- **Style:** the clear win. Tone distance dropped by 0.24, and by eye the rendering is now the dense graphite of 002/004, not FLUX.2's lighter look.
- **Dragon identity:** up by +0.09 in two-shots.
- **e08 (Dragon left, hand on Panda's shoulder) still fails both seeds, but in a different way.** Without the LoRA it made Panda/Dragon *hybrids*. With the LoRA both characters are clean and on-model, but they are **swapped**: Panda is on the left with his paw on Dragon's shoulder. The scorer is region-based, so it scores this as negative/negative. Correct, because the layout instruction was not followed.
- So the LoRA fixes identity leakage, but FLUX.2 has no layout control. This is the argument for Run B (separate plates + masked inpaint), or for using FLUX 3 + bboxes for two-shots.

**Failure, logged:** the first "no references" eval crashed. `Flux2KleinEdit` cannot take an empty reference list (`mx.concatenate` TypeError). `gen_batch.py --refs-per-char-zero` now uses the txt2img `Flux2Klein` class. I deleted the failed run folder (6 s, no outputs); its entry stays in `runs/index.jsonl`. Text-only LoRA vs no-LoRA is queued after the 9B baseline.

## 2026-12-13 ~02:06: FLUX.2 klein 9B q6 ran out of memory; Claude Code reaped background jobs

- The 9B q6 baseline got through **3/20 images**:
  - **117–178 s per image**, against about 17 s for 4B + LoRA;
  - **MLX peak 23.1–23.2 GB** on a 24 GB machine, swap up to 10 GB, available memory down to 3.1 GB.
- Claude Code's background-shell reaper ("system critically low on memory") then killed the 9B job and the other background shells: the Trackio dashboard, the results watcher and the queued text-only eval.
  - `runs/<9B>/summary.json` was written by hand from system.jsonl, with `killed` set and `exit_code` null.
  - Afterwards: swap 2 GB, 89% memory free.
- **Finding for the article:** with its 8B Qwen3 text encoder, 9B at q6 does not fit on 24 GB alongside a desktop session; even q6 peaks above 23 GB. Options:
  - q4 with apps closed, or
  - encode the prompts first and unload the text encoder (a mflux MemorySaver-style callback).
  - Not worth it for this project: 4B + LoRA already gets the style, at roughly 7–10× the speed.
- Not restarted automatically, per the reaper's rule. Waiting for Anuj.

## 2026-12-13: Decision: drop FLUX.2 klein 9B, smaller models only (Anuj)

- 9B is out of scope. Candidates: FLUX.2 klein 4B (+ LoRA), FLUX 3 Klein; Qwen-Image-2.1 q4 stays as a reference result only.
- Restarted after the out-of-memory reap: the Trackio dashboard, the results watcher, and the text-only eval (4B with vs without the A0 LoRA).

## 2026-12-13: Dataset v1 approved (Anuj) → Run A1 queued

- `data/manifest.jsonl` has 73 rows; **70 approved** for training (`train/data-A1/`):
  - 40 cleaned published crops (captions reused from A0);
  - 30 local FLUX 3 fill images.
- 3 rejected, with reasons: third ear from the edit; mug removed by the edit; off-style 001 rear Panda.
- **Caption policy: describe what was drawn, not what was asked for.** Example: the "dragon back-over-shoulder" s1 is captioned as a right-facing profile. Only s2 is a true rear three-quarter view.
  - True rear views in the set: 2 (dragon s2, panda s2), plus 1 published apologise crop.
  - True front views remain rare.
  - Coverage of these cells still needs Nano Banana/Codex.
- Every fill row keeps the requested prompt alongside the actual caption. That gap is itself article material: prompt adherence of reference-conditioned FLUX 3.
- Run A1: same recipe as A0 (512², r16, q8), 22 epochs = 1,540 steps, 4 preview prompts including e08-like layout and a rear view.
  - Then the same eval (with refs and text-only), so A0 → A1 isolates the effect of the fill data.

## 2026-12-13 07:47: Text-only eval (no reference images): A0 LoRA vs no LoRA, distilled FLUX.2 4B

| Run | single margin | two-shot OK | Panda | Dragon | tone dist |
|---|---|---|---|---|---|
| prompt only (floor) | 0.271 | 6/8 | 0.173 | 0.250 | 1.047 |
| prompt + A0 LoRA | 0.284 | 6/8 | 0.197 | 0.346 | 0.800 |
| refs only | 0.309 | 6/8 | 0.223 | 0.268 | 0.846 |
| refs + A0 LoRA | **0.324** | 6/8 | 0.190 | **0.360** | **0.606** |

- Per-image times (22–28 s) are not comparable with the earlier runs, because system load differed. Re-bench before quoting speed.
- By eye (seed 7, `runs/*norefs-*/sheet_s7.png`):
  - **Without the LoRA**, the prompt-only images are a generic "cute cartoon" panda and dragon:
    - the dragon is a western/lizard type;
    - Panda's spectacles read as sunglasses;
    - **e08 is a Dragon with a panda face**: full leakage.
  - **With the LoRA**, the dragon is the series design (horns, whiskers, scaled chest, adult). Panda's spectacles and hoodie are correct.
  - e08 again has two clean characters, **swapped left/right**.
- So identity and style come from **both** sources, and they add up. The LoRA alone carries most of Dragon's identity: margin +0.10, close to the +0.11 that refs+LoRA adds. References add the most for Panda.
- The e08 layout failure is **independent of identity**, in every FLUX.2 configuration. FLUX.2 does not follow left/right instructions in this prompt. Next step for two-shots: FLUX 3 + bboxes, or the Run B plate + masked inpaint.

## 2026-12-13: Two-shot track: FLUX 3 + bboxes (Anuj: "run the FLUX 3 bbox approach for two-shots too")

- Eval set v2: added 6 harder held-out two-shots, e11–e16 (the old set is kept as `eval/prompts.v1.yaml`):
  - Dragon-left handover;
  - Dragon leaning over Panda (overlap/depth);
  - large-foreground Dragon with small-background Panda (size contrast);
  - Dragon-left seated with Panda pointing;
  - Panda asleep while Dragon sets down a mug (prop contact);
  - back-to-back.
- Queued after Run A1:
  - FLUX 3 + refs + bboxes on all 10 two-shots × seeds 7/42/123 (30 images);
  - no-bbox control on e11–e16 (18 images).
- Note: the A1 eval picks up v2 automatically (16 scenarios). Compare A0 against A1 on the e01–e10 subset only, from scores.jsonl.

## 2026-12-13 10:05 — A1 preview grids reviewed
Figures: `notes/figures/A1-preview-grid.png` (8 checkpoints x 4 prompts), `notes/figures/A1-preview-final.png` (step 1540, full res).
Previews are base 4B, 20 steps, fixed seed, during training.
- Step 0: the base model doesn't know the tokens and draws photoreal humans. Step 220: style is there, identity is mush. Step 440: both characters recognisable. Steps 660–1100: stable.
- Dragon (prompt 1): horns, whiskers, scales, adult proportions and no clothing are all good from 660 on. Whiskers are sometimes drawn as dripping strands into the mug (1540).
- Panda front, worried (prompt 2): the spectacles and hoodie hold, but tube/headset-like clutter keeps appearing on the shoulder (660, 880, 1540). The worried expression is weak.
- Duo (prompt 3): Dragon left and Panda right are correct from 660 on, but the claw on the shoulder never appears. Panda's face is off at 1320 and fine at 1540, though small and cute.
- Panda rear three-quarter (prompt 4): 1100 and 1320 come close (back and shoulder turned). At 1540 it drifts back to a side profile. Rear views are still undertrained, so batch-02 should target them.
- Candidate checkpoints: 1100 or 1320 vs 1540. Next: eval 1320 on the same set (cheap, ~10 min) before settling.

## 2026-12-13 10:05 — A1 text-only eval done; static results browser
- A1 text only (no refs), e01–e10: single 0.307, two-shot 6/8, Panda 0.181, Dragon 0.289, tone 0.638. e11–e16: 8/12.
  Same picture as A1 + refs: the 70-image set did not move automatic scores vs A0.
- Built `scripts/build_gallery.py` -> `gallery/index.html` (static, offline; thumbnails in gallery/thumbs).
  Sections: metrics (e01–e10 fair subset + e11–e16), metric definitions (why no F1/FID; CLIPScore next), every run's
  outputs side by side per scenario with per-image scores, held-out eval set with bbox diagrams, training set
  (approved + rejected, raw crop before cleanup, captions, requested fill prompts), reference images, loss curves and
  training previews per checkpoint.
  Bug caught while checking it: suffix globbing put the A1 run under the "FLUX.2 4B · refs" column; now exact match.

## 2026-12-13 10:45 — CLIPScore added; A1@1320 eval queued
- `eval/score.py` now adds `clip_score` per image (CLIP ViT-L/14, 100·max(cos,0), image vs *scenario text only*,
  because the shared canon/style text overflows the 77-token window and is identical for every image).
  Backup of the old scorer: `eval/score.v1.py`.
  Sanity check (A1 e01 seed 7, Dragon pouring tea): own text 30.1; wrong scenes 14.8 (Panda yawning) and 18.8 (server rack).
  Gotcha: on this transformers version `get_image_features` returns an output object, not a tensor; use `model(**x).image_embeds/.text_embeds`.
- score.py now skips images whose meta has no eval `scenario` (e.g. the wrapper test), so `--all` is safe.
- `scripts/queue_A1_1320_clip.sh` (after the FLUX 3 two-shot queue):
  1. extract the A1 step-1320 adapter and eval it (refs + text only);
  2. rescore all runs with CLIP (`--no-trackio`, to avoid duplicate Trackio runs; the jsonl files are canonical);
  3. rebuild the gallery.
- FID/KID: the bottleneck is the real reference set (~40 on-model crops), not the number of generated images. Plan if wanted:
  KID on DINOv2 features with bootstrap CIs, using all 43 crops as the real set and 100–200 generated per setup.
  Report it only if the CIs separate the setups.

## 2026-12-13 11:00 — Budget estimate for teacher-model data (OpenRouter)
Current approved set: Panda 26 (3/4 16, front 7, rear 2, profile 1, full body 2, close-up 1); Dragon 30 (3/4 27, profile 3,
rear 1, full body 2, close-up 1); duo 14; backgrounds 0.
Tier A target (LoRA v2): +~100 approved (balanced views, Panda +35, Dragon +37, duo +16, backgrounds +10).
Assumes about 50% approval for sheet cells and 60% for single images, so ~144 sheet cells (36 sheets, 2x2) + ~44 single images.
Estimated cost: Nano Banana 3 ~$3 (priced per image, so a 2x2 sheet ~ $0.01/cell), Seedream 5.5 ~$6, Hunyuan 3.5 / FLUX 3.1 ~$1.5. Add ~30% for retries.
Tier B (distillation into a 1-2B student, ~400 approved): ~3x Tier A -> NB3 ~$10-12, cheap models ~$4-5.
Costs are estimates from OpenRouter token prices; the bake-off logs real cost per request.

## 2026-12-13 11:10 — FLUX 3 two-shot track: results + visual check
Runs: `flux3-q8-refs-bbox-duo10-3seeds` (44 min, 84 s/img) and `flux3-q8-refs-nobbox-duo-v2` (26 min). Figure: `notes/figures/twoshots-e11-e16.png`.

| setup | e07–e10 placed | e11–e16 placed | Panda margin | Dragon margin | CLIP (e11–16) | s/img |
|---|---|---|---|---|---|---|
| FLUX 3 + refs + bbox | 12/12 | 18/18 | 0.267 | 0.374 | 32.6 | 85 |
| FLUX 3 + refs, no bbox | – | 18/18 | 0.277 | 0.331 | 31.6 | 80 |
| FLUX.2 4B + A1 + refs | 6/8 | 8/12 | 0.241 | 0.250 | (after rescore) | 18 |

Visual check (seeds 7, 42):
- FLUX 3 puts Dragon on the LEFT whenever asked (e11, e14), with or without boxes. Text left/right is enough for FLUX 3; the boxes mainly tighten framing and size (e13 Dragon larger) and lift Dragon identity a bit.
- A1/4B: e11 swaps sides (Panda holds the laptop on the left). e14 draws TWO dragons and swaps attributes (Panda has the crossed arms, Dragon points): duplication + attribute leakage, which the placement metric scores as a miss.
- e15 "Panda asleep": FLUX 3 mostly gets eyes closed or head down; A1's Panda is awake. Placement metric can't see it; this is what CLIPScore/human review is for.
- e16 "back to back": every setup draws side by side, shoulder to shoulder. Nobody gets true back to back.
Conclusion: two-shots should come from FLUX 3 (bbox optional); the 4B LoRA is for fast single-character panels. Matches Run B's plate+inpaint idea: FLUX 3 layout, then 4B+LoRA can touch up identity if needed.

## 2026-12-13 11:40 — A1 step 1320 vs 1540; all runs rescored with CLIP
- e01–e10:
  - 1320 + refs: single 0.308, duo 6/8, CLIP 32.4, tone 0.543.
  - 1540 + refs: single 0.310, duo 6/8, CLIP 31.6, tone 0.605.
  - Text only: 1320 single 0.313, tone 0.643; 1540 0.307, tone 0.638.
  - e11–e16: both checkpoints 8/12.
- Visual (seed 42, e01–e06, `notes/figures/A1-1320-vs-1540-single.png`): almost identical images. The checkpoint doesn't matter;
  we keep 1320 (slightly better tone/CLIP), i.e. the last ~200 steps add nothing.
- Shared failures, both checkpoints, refs or not:
  - e02 asks for rear three-quarter and every image faces the viewer.
  - e04 asks for pure profile and gets three-quarter.
  - e06 "yawning" comes out laughing.
  - e01 "pouring tea from a teapot" mostly comes out sipping from a mug.
  Views outside three-quarter/front are the gap, exactly where the training data is thin (Dragon rear 1, Panda profile 1).
  This is the case for the teacher-model data batch.
- CLIPScore (single-character scenes, median) only spans 29.4–30.8 across ALL setups, so it barely separates models; on two-shots
  FLUX 3 + bbox is highest (35.4 on e07–e10). It can't see view direction (e02 rear vs front scores the same).
  Keep it as a sanity metric, not a decider.

## 2026-12-13 12:00 — OpenRouter teacher bake-off (batch-02), $0.501 spent of $1
- Run: `runs/20261213-115059-openrouter-bakeoff`. 12/12 succeeded, no refusals, 4 min wall.
  Images: `data/incoming/openrouter/<model>/`. Ledger: `data/incoming/openrouter/ledger.jsonl` (all costs reported by the API).
  Figure: `notes/figures/b02-bakeoff.png`.
- Actual cost per request (2K sheet / 1K single):
  - Hunyuan 3.5 preview: $0.024 / $0.024 (flat).
  - FLUX 3.1: $0.030 / $0.015.
  - Nano Banana 3: $0.062–0.073 / $0.057. It bills 850–2350 reasoning tokens per image, which is why it's ~1.6x my estimate.
  - Seedream 5.5: $0.059 / $0.044, of which $0.024 is the fee for 3 reference images.
- Visual:
  - Every model drew every requested view, including rear and profile (the exact gap our LoRA can't do).
  - Nano Banana and Hunyuan made clean separated cells.
  - Hunyuan draws each cell as a framed paper card with a yellow tint (chroma +3.2); intake should crop inside the frame and desaturate.
  - FLUX 3.1 gives no gutters, small full-body figures, and a humanoid Dragon body (human legs/feet).
  - Seedream and FLUX 3.1 missed "looking back over the shoulder" in cell 4. Nano Banana and Hunyuan got it.
- DINO identity margin per cell (median; for comparison, our local 4B+LoRA gets ~0.31):
  - Hunyuan 0.380.
  - Nano Banana 0.371.
  - FLUX 3.1 0.357.
  - Seedream 0.352.
  - All 36 cells are positive, rear views included.
  Tone distance (~1.0) isn't comparable here: sheet cells are mostly blank paper.
- Cost per usable cell: Hunyuan ~$0.006, FLUX 3.1 ~$0.0075, Seedream ~$0.015, Nano Banana ~$0.017.

## 2026-12-13 12:20 — Batch-03 launched; intake + approval tooling
- Batch-03 pack `data/prompts/openrouter/batch-03.jsonl`:
  - 14 Hunyuan 2x2 sheets (7 per character): profiles, rear, front expressions, full body, close-ups, actions, mixed.
  - 2 Nano Banana singles (rear three-quarter look-back, one per character).
  - Avoids every eval view+pose+expression combo (listed in the generator comment).
  - Budget ledger cap $1.00 total; expected ~$0.95.
  - Cost estimates raised for Nano Banana (reasoning tokens) and Hunyuan, so the cap check is conservative.
- `scripts/intake_cells.py`: splits each sheet at the widest blank gap, trims plain margins (removes Hunyuan's paper cards),
  insets 1.5%, then tone-maps to monochrome on the reference paper colour. Hunyuan's yellow cast is gone, and all sources
  now share the comic's paper tone.
  Draft captions = trigger + requested cell text; singles fall back to the prompt's View/Pose/Expression lines.
  Never overwrites a reviewed cell.
  Checked on the 36 bake-off cells: clean splits for all 4 models.
- `scripts/review_server.py` (127.0.0.1:8766): click/keyboard approval.
  - Captions are editable.
  - Six reject reasons.
  - Per-source acceptance rate and $/approved image, live.
  - Writes into each cell json plus an audit log `data/incoming/cells/decisions.jsonl`.
  - `--commit` appends approved cells to data/manifest.jsonl.
  Captions are DRAFTS from the request; the reviewer must correct them to what is actually drawn (A1 lesson).

## 2026-12-13 12:45 — Batch-03 done ($0.938 of $1), sheet cropping fixed, first review calls
- Batch-03: 14 Hunyuan sheets ($0.024 each), 2 Nano Banana singles ($0.0525, $0.0483). Ledger total $0.9381; no failures.
  94 cells now queued for review (36 bake-off + 58 batch-03).
- Cropping bug: the fixed-threshold gutter finder cut through Hunyuan cards when a card had a large blank area.
  New method: cells = connected regions.
  - "cards" sheets: grey cards over most of the page. Opening, escalating 3→16 iterations, until 4 cards separate.
  - "ink" sheets: white cells or no gutters. Dilate the ink so each drawing is one blob, pad 2% within the quadrant.
  - Fallback: halves, strip gutter-coloured edges, then trim.
  23 of 28 sheets resolve by regions. The 5 fallbacks (FLUX 3.1 and Seedream turnarounds, Hunyuan panda close-ups/full body/mixed)
  are flagged "check crop edges" in review. "bad crop" was added as a reject reason.
- Anuj's first review calls (in chat, recorded as rejections, reason artifact/anatomy):
  - b03-dragon-profiles c3: no hands.
  - b03-dragon-rear c3: two tails.
  - b03-dragon-rear c4: laptop with two screens.
  Pattern: Hunyuan's failures are anatomy/object errors, not identity. Its cheap per-cell price must be judged on acceptance rate.

## 2026-12-13: Teacher cells approved ("lgtm", Anuj) → Run A2 queued

- Batch-02/03 review: **91 approved, 3 rejected** (all Hunyuan, artifact/anatomy: no hands, two tails, two-screen laptop).
  - The 91 were approved in bulk from chat ("lgtm") after Anuj's spot review in the UI. Each cell json carries `approval_mode: bulk-lgtm-chat`, so they stay distinguishable from per-cell clicks.
  - Acceptance by source (on this review depth): Hunyuan 62/65 (95%), Nano Banana 3 11/11, Seedream 5.5 9/9, FLUX 3.1 9/9.
  - $/approved cell: Hunyuan ≈ $0.0066, FLUX 3.1 ≈ $0.0083, Seedream ≈ $0.018, Nano Banana 3 ≈ $0.027.
- `review_server.py --commit` → manifest 164 rows, 161 approved.
- `train/data-A2/` = data-A1 (70) + 91 teacher cells (prefixed `t-<model>-`); captions = reviewed drafts.
- Run A2: same recipe as A1, 9 epochs = 1,449 steps. Eval at **step 1320** (A1's chosen checkpoint), refs + text-only, so A1@1320 vs A2@1320 isolates the teacher data at equal steps.
- Question to answer: do rear / pure-profile / yawning / pouring (A1's shared failures) improve?

## 2026-12-13: Codex batch-04 prompt pack (for Anuj to run, $0)

- `scripts/make_codex_pack.py` → `data/prompts/codex/batch-04.{md,jsonl}`: 6 2×2 sheets + 4 two-shots = up to 28 cells.
  - Sheets: dragon rear, dragon profiles + pouring, dragon yawning + hands, panda profiles, panda yawning, panda rear.
  - Two-shots: Panda-left mug handover, Dragon-left flipchart, both from behind, fist bump in profile.
  - Every prompt adds an explicit anatomy line (two hands, one tail, one prop each), after the Hunyuan rejections.
  - Checked against e01–e16: no eval combo is reused.
- `intake_cells.py` now also reads job meta from `data/prompts/codex/*.jsonl`; two-shot captions keep both triggers in left/right order.

## 2026-12-13 16:20: Run A2 result: flat on the eval prompts, better with caption-style prompts

| @1320 | single margin | two-shot OK | Panda | Dragon | tone dist | CLIP |
|---|---|---|---|---|---|---|
| A1 refs | 0.308 | 0.70 | 0.218 | 0.308 | **0.529** | **32.6** |
| A2 refs | **0.311** | 0.70 | **0.236** | 0.255 | 0.587 | 31.6 |
| A1 text | **0.313** | 0.70 | 0.217 | **0.278** | **0.643** | **32.5** |
| A2 text | 0.309 | 0.70 | 0.212 | 0.269 | 0.721 | 31.0 |

- By eye (`notes/figures/A1-vs-A2-singles-s{7,42}.png`): the same four failures as A1. e02 still faces the viewer, e04 still 3/4, e06 laughs instead of yawning, e01 holds the teapot to the mouth. A2 lines are slightly lighter/cleaner (Hunyuan-ish) → tone distance +0.06–0.08.
- Training data: rear captions 3 → 31, profile 4 → 27, but **yawn 0, pour 0** (no teacher cell covered them) → those two could not improve.
- **Probe** (`notes/figures/probe-caption-style-A1-vs-A2.png`): 4 prompts in the training-caption format (trigger, dpvdstyle, view first, no canon paragraph), text-only:
  - both LoRAs draw true rear views; A2's are on-model (dorsal mane spikes, scaled tail, panda ears under the hood), A1's rear Dragon is a smooth humanoid and its rear Panda reads as a person in a hood;
  - pure left profile still fails in both (3/4); spectacles drop out in 3 of 4 Panda images;
  - faint signature-like scribbles in 2 images (training data artifact to look for).
- **Finding for the article:** the eval prompt (scenario + long canon/style paragraph) overrides the LoRA's view words. The e02 text also asks for "snout and whiskers visible", which pulls the head round. Production prompts should use the caption format.
- Queued: full A1 vs A2 eval with `--short-prompt` (text-only + refs).

## 2026-12-13: OpenRouter cap raised to $5 total (Anuj) → batch-05

- `scripts/make_batch05.py` → `batch-05-sheets.jsonl` (12 themes × 2 characters = 24 2×2 sheets, sent to Nano Banana 3 **and** Hunyuan 3.5 = 48 sheets, up to 192 cells) and `batch-05-duos.jsonl` (12 two-shots, Nano Banana 3 only).
  - Themes: yawn, pour, profile-left, profile-right, rear, hands, expr-front, expr-3q, fullbody, desk, objects, sitting.
  - Same prompt in both models → a clean per-model comparison (acceptance, $/approved, style drift).
  - Anatomy line added; Panda spectacles stated in every prompt. Eval combos avoided.
  - Estimated ≤ $3.8 on top of $0.938 spent; the ledger cap ($5) is enforced per request.
- Previews "not good at all" (Anuj): they come from the undistilled Base 4B at `guidance: 1.0` (CFG off). To test: same checkpoint with guidance ~4 once the GPU is free.

## 2026-12-13 17:00: Short (caption-style) prompts: A1 vs A2 @1320, full eval

| @1320, short prompt | single margin | two-shot OK | Panda | Dragon | tone dist | CLIP |
|---|---|---|---|---|---|---|
| A1 text | 0.299 | 0.95 | 0.235 | **0.267** | **0.512** | 32.3 |
| A2 text | **0.314** | **1.00** | 0.234 | 0.247 | 0.671 | **32.8** |
| A1 refs | **0.330** | **1.00** | 0.258 | **0.284** | **0.460** | 32.6 |
| A2 refs | 0.326 | **1.00** | **0.271** | 0.224 | 0.511 | **32.9** |

- **Prompt format matters more than the data change:** two-shot placement 0.70 → 0.95–1.00 and tone distance improves for both LoRAs (A1 refs 0.529 → 0.460), just by dropping the canon/style paragraph.
- By eye (`notes/figures/A1-vs-A2-short-s{7,42}.png`):
  - e02 rear 3/4 now correct in all 8 images (was 0/8 with the long prompt). A2's Dragon is on-model (mane, scales, tail); A1 text-only draws a smooth humanoid.
  - A1 text-only goes off-canon without the canon paragraph: **Dragon with bat wings (e03, both seeds)**, **Panda without a hoodie (e05/e06)**. A2 keeps canon in all of them → the teacher data taught identity the canon paragraph used to supply.
  - Still wrong everywhere: e04 pure profile (3/4), e06 yawning (open-mouthed shock; no yawn data until batch-05), e01 pouring partial.
  - **With refs + short prompt: speech-balloon edges and a `</>` hoodie logo leak in** (A1 and A2, e04/e06): the refs carry balloon fragments and the short prompt lost the "no speech bubbles/logos" line. Fix: append "no speech bubbles, no logos" to short prompts.
- Decision for production prompts: **short caption-style + A2-type LoRA**; keep a forbid tail. A2's style drift (text-only tone 0.67 vs 0.51) remains the cost of the Hunyuan-heavy teacher data.

## 2026-12-13: Batch-05 stopped at the OpenRouter key's own limit; preview guidance fixed

- Batch-05: 19 of 48 sheets made (all Dragon themes except Hunyuan desk, objects ×2, sitting ×2), then **HTTP 403 "Key limit exceeded (total limit)"** on every request: the key itself has a spending limit in the OpenRouter dashboard (hit at ledger $1.911). 403s are not billed (booked $0). Only Anuj can raise it; `openrouter_gen.py` skips existing files, so a rerun resumes.
  - Missing: all 24 Panda sheets, 12 two-shots, 5 Dragon sheets ≈ $2.05 more → ≈ $3.96 total, under the $5 cap.
  - 76 new cells queued for review; 28 used fallback halves (NB3 white-on-white sheets where tails cross quadrants). By eye these are clean whole drawings, a few tight at tail/horn tips.
- **Preview fix:** mflux uses the config's `guidance` only for preview images (training noise prediction passes `guidance=None`). With `guidance: 1.0` CFG is off on the undistilled Base model → mushy previews. Probe (`notes/figures/A2-preview-cfg-probe.png`, A2@1320, 28 steps): cfg 3.5 and 5 give clean, on-model singles (Dragon with mug, Panda at laptop, rear-3/4 Panda); the two-shot preview stays broken at any cfg (Panda drawn as a spiky humanoid) → Base-model previews are not useful for two-shots. A3+ configs: `guidance: 3.5`, `steps: 28`.

- 17:44: Anuj: 'pending one look fine' → the 76 pending batch-05 Dragon cells (NB3 40, Hunyuan 36) approved in bulk (`approval_mode: bulk-lgtm-chat`) and committed; manifest now 240 rows. Batch-05 resumed after Anuj raised the key limit; its remaining cells will need their own review.

## 2026-12-13: Batch-05 complete ($3.97 total) → Run A3 started

- Batch-05 finished after the key-limit raise: 48 sheets + 12 two-shots, ledger **$3.9675** of $5.
  - Two-shots (`notes/figures/b05-duos.png`): left/right correct in 12/12, both characters on-model; Nano Banana adds desk + laptop + mug to almost every scene (prop-prior risk).
- Anuj: "pending ones look fine" → 128 more cells approved in bulk (NB3 68, Hunyuan 60).
- Teacher cells approved in total: Hunyuan 158/161, NB3 119/119, Seedream 9/9, FLUX 3.1 9/9 (bulk approvals → acceptance is an upper bound).
- `train/data-A3/` = data-A2 (161) + 204 batch-05 cells = **365 images** (published crops now 40/365 ≈ 11%).
- Run A3: same recipe, 4 epochs = 1,460 steps, previews at CFG 3.5 / 28 steps. Eval @1320 with `short2` prompts (short + "no text, no speech bubbles, no logos"); A2@1320 re-run with the same prompts for a like-for-like comparison.
- Watch: style drift (published crops are only 11% of the set) and the laptop/mug prior.

## 2026-12-13 21:00: Dataset audit with a vision LLM (step 1 of the A4 cleanup)

- `scripts/vlm_audit.py`: Claude Haiku 5.5 via OpenRouter, reasoning off, fixed JSON questions (character/ear/arm/tail counts, eye patches, spectacles, human-like hands, wings/clothing, duplicated props, visible props, view, text/bubbles); flags computed in code. 371 images (all manifest rows + the 3 rejected cells), **$0.14**; ledger now $4.12 of $5.
  - First run crashed after 44 images (rows without captions; counts returned as strings); fixed and resumed. Reasoning-on mode spent all tokens on reasoning (empty content) → reasoning off.
- **Calibration:**
  - Positive controls (Anuj's 3 rejects): 2/3 get a specific flag (two tails ✓; "no arms visible" for the no-hands dragon ✓); the two-screen laptop is missed (only a view mismatch).
  - Negative controls (published crops): weak flags on ~8/43 (missing hand 4, no arms 2, eye patch 2) → noise floor ~15–20%. View/action judgements disagree with human-checked captions on ~half the crops → **not used** to rewrite captions.
  - Black paws are canon (Anuj confirmed) and are not flagged.
- Generated images with a specific flag: 84/328 (teacher cells in the review UI: 73). Flag rate by source (any serious flag): Nano Banana 20%, Hunyuan 34%, local FLUX 3 fill 30%, Seedream 56%, FLUX 3.1 44%.
- Review UI: new filter "approved + audit-flagged" shows the flags + the model's note; `--commit` now also syncs re-review decisions and caption edits back into the manifest.

- Anuj re-reviewed the audit flags: 'mostly not complete images, rather cropped, but they are fine' → all flagged cells kept. Most anatomy flags (missing hand/arms) are crop-induced false positives.
- **A4 data** (`train/data-A4/`, log `data/captions-A4.jsonl`): the same 365 images; 118 captions gained the props the audit saw but the caption did not name (", with laptop, mug in the scene"; whitelist laptop/mug/monitor/keyboard/tablet/book/notebook/plant/window/city skyline/desk/chair); the 40 published crops repeated 3× → 445 files, published share 11% → 27%. Eye patches not added to captions (would move the feature out of the trigger).
- Run A4 queued behind the A3 eval: 3 epochs = 1,335 steps, CFG-3.5 previews, eval @1320 short2 text-only + refs.

## 2026-12-13 21:35: A3 vs A2, like for like (@1320, short2 prompts)

| @1320 short2 | single margin | two-shot OK | Panda | Dragon | tone dist | CLIP |
|---|---|---|---|---|---|---|
| A2 text | 0.313 | 1.00 | 0.246 | 0.272 | 0.763 | 32.3 |
| **A3 text** | **0.322** | 0.95 | **0.259** | **0.308** | **0.668** | 32.1 |
| A2 refs | 0.320 | 1.00 | 0.266 | 0.220 | 0.517 | 32.8 |
| **A3 refs** | **0.329** | 1.00 | **0.272** | **0.290** | **0.500** | 32.3 |

- A3 better on every identity number and on tone; placement equal except one two-shot (text-only). CLIP −0.5 (noise level).
- By eye (`notes/figures/A2-vs-A3-short-s42.png`): pouring fixed (e01, both modes), e02 rear correct, yawning partial (text-only), pure profile still 3/4, laptop added to e01 refs (prop prior), one corner scribble.
- The "no speech bubbles, no logos" tail (short → short2) made A2 slightly worse on tone (text 0.671 → 0.763), so tone comparisons must stay within one prompt version.
- 21:36: A4 queue failed instantly (exit 2): config name mangled by the sed that derived the queue script (A3→A4 ran before the config rename). Fixed, the two empty failed run dirs removed, A4 restarted.

## 2026-12-14 00:25 — A4 (clean captions + published crops 3x) vs A3, short2 @1320
| run | single | placement | panda | dragon | tone | CLIP |
|---|---|---|---|---|---|---|
| A3 text | 0.322 | 0.95 | 0.259 | 0.308 | 0.668 | 32.1 |
| A4 text | 0.299 | 1.00 | 0.278 | 0.303 | 0.644 | 31.8 |
| A3 refs | 0.329 | 1.00 | 0.272 | 0.290 | 0.500 | 32.3 |
| A4 refs | 0.327 | 1.00 | 0.271 | 0.291 | 0.477 | 32.3 |
- Training 21:34–~23:55 (incl. cfg-3.5 previews ~10 min per checkpoint), eval 2x ~9.5 min, peak 8.99 GB.
- By eye (`notes/figures/A3-vs-A4-short-s{42,7}.png`, sheet script `scripts/sheet_compare.py`): e02 rear now a true full rear view with tail (better); tone slightly closer to refs; e09 laptop/monitor prop prior unchanged; e04 still 3/4 not profile.
- Regression: A4 text-only puts WINGS on the dragon in duos (e08, e10, e12, e14 s42; e12 also in refs). Panda spectacles often missing text-only (A3 too). `</>` hoodie logo with refs persists.
- Verdict: A4 is not a clear win over A3; caption props + crop repeats did not fix the laptop prior and added a wing drift in text-only duos.

## 2026-12-14 ~01:00 — Diagnosis: captions describe the request, not the image → data-A5
- Balance was fine (panda 207 / dragon 196 / duo 42 images in A4; LoRA covers all blocks). Problem is caption truth:
  audit of the 365 training images: 236 (65%) have ≥1 flag; ~140 single-char view mismatches (incl. 21 "profile" captions
  on three-quarter images → explains why pure profiles never come out); ~100 anatomy/canon flags (human-like dragon
  hands, missing hands/arms, one eye patch, partial spectacles) → the LoRA learns those flaws.
- Triggers carried no class meaning: at A4 step 440 "dvpnda" previews were a human man in hoodie + glasses (also a
  suited man in the duo). Eye patches missing at 880/1100; duo = two dragons at 1100.
- The audit's own view verdict is noisy (flags "profile right" captions on images it calls "profile right", left/right
  unreliable), so only COARSE view classes are rewritten, without left/right, and head-turned poses ("looking back
  over the shoulder") are left alone (the audit reads the head as the view).
- `scripts/build_data_A5.py` → train/data-A5: 98 anatomy-flagged teacher cells dropped (published crops never dropped),
  53 views rewritten (profile→3q 21, front→3q 9, 3q→front 9, rear→rear3q 5, ...), class nouns "dvpnda panda",
  "vbdrgn wingless dragon" (also in preview prompts). 267 images, 347 files (published 3x). Panda 156 / dragon 157 /
  duo 34 files. Log `data/captions-A5.jsonl`. No OpenRouter spend.
- Eval "short3" = short2 + the same class nouns (`gen_batch.py --class-nouns`). A5 = same recipe, 4 epochs = 1388 steps,
  eval @1320. Queue `scripts/queue_stage3_A5.sh`.
- 08:32: A5 step-440 previews vs A4 (`notes/figures/A4-vs-A5-previews-440.png`): panda is a panda in all 3 panda prompts (A4: human man x2), duo = dragon + panda with claw on shoulder, rear 3q correct. Eye patches still faint/missing on the duo panda. Loss@440 0.48 (A4 0.60-0.62; not comparable, captions differ).
- 09:26: A5 previews 880/1100 (`notes/figures/A5-previews-880-1100.png`): duo stays dragon+panda at 1100 (A4@1100: two dragons). Panda eye patches still weak (880 none; 1100 faint on front panda, present on duo panda but spectacles missing there).

## 2026-12-14 10:05 — A5 (recaptioned, class nouns) vs A3/A4 @1320
| run | single | placement | panda | dragon | tone | CLIP |
|---|---|---|---|---|---|---|
| A3 text (short2) | 0.322 | 0.95 | 0.259 | 0.308 | 0.668 | 32.1 |
| A4 text (short2) | 0.299 | 1.00 | 0.278 | 0.303 | 0.644 | 31.8 |
| A5 text (short3) | **0.352** | 1.00 | 0.237 | 0.303 | 0.706 | 32.4 |
| A3 refs (short2) | 0.329 | 1.00 | 0.272 | 0.290 | 0.500 | 32.3 |
| A4 refs (short2) | 0.327 | 1.00 | 0.271 | 0.291 | 0.477 | 32.3 |
| A5 refs (short3) | **0.349** | 1.00 | 0.265 | 0.303 | 0.500 | 32.4 |
- Train 07:18–09:41 (8609 s incl. previews), eval 2 x ~11 min, peak mem 19.4 GB, swap stable ~5 GB.
- Prompt versions differ (short3 = short2 + class nouns), so tone is only roughly comparable.
- By eye (`notes/figures/A3-vs-A5-short-s{42,7}.png`): best single-character identity so far; e02 text-only true rear view
  with tail; e01 refs no longer adds a laptop; wings gone from e08/e10/e14 (A4 had them) but e12 "dragon leans over"
  shows wings in BOTH modes. Unchanged: e04 profile still 3/4; e09 monitor/laptop; text-only panda loses spectacles in
  most duos and in e05 (refs mode keeps spectacles + eye patches); `</>` hoodie logo with refs.
- Verdict: A5 = best checkpoint (single identity +0.02–0.03 over A3 in both modes). Text-only spectacles and pure
  profile remain; refs mode covers spectacles.

## 2026-12-14 10:20–10:35 — Production setup + 007 redo
- `scripts/make_panel.py` (panel spec YAML → text-free panels): singles → FLUX.2 4B q8 + A5 LoRA + 2 refs, short3
  prompt, 4 steps; two-shots → FLUX 3 q8 + refs + canon + bbox, 16 steps. One model in memory at a time. Routing from
  the data: FLUX 3 bbox duo dragon margin 0.42–0.45 vs A5 refs 0.30 (panda equal), at 85 s vs 18 s per image.
- Smoke test `production/panels-demo.yaml` (run 20261214-102025-panels-demo): 8 images in 252 s, singles 12–27 s,
  duos 72 s, peak 11.2 GB. A pose-matched profile ref (panda-002-r2-listening-profile) gave a near-true profile, which
  text never did → per-panel refs are the fix for views. Dragon reading a printout came out squat (baby-like risk).
  Fake text scribble on a book (p1).
- 007 "LGTM" redo `production/007-lgtm.yaml` (run 20261214-102458-007-lgtm-redo): 4 panels x 3 seeds at 1152x768,
  399 s total. Draft page with my picks (p1 s1, p2 s2, p3 s1, p4 s1) via `scripts/assemble_page.py` →
  `notes/figures/007-redo-vs-original.png`. All 4 on canon; the two-shot matches the original layout.
  Gaps vs original: characters framed too large (prompts asked for empty space for balloons, ignored); sparser
  backgrounds (one laptop instead of two monitors in p1); lighter, flatter tone than the original's dense graphite.

## 2026-12-14 10:40–11:10 — Filling the two 007 gaps: balloon room + tone
- mflux has no masked outpainting for klein/FLUX 3; Flux2KleinEdit only takes reference images (+ image_strength).
  `scripts/outpaint_panel.py`: shrink the panel (0.68–0.78), anchor it away from the original's balloon area, fill the
  rest with paper, then instruction-edit with the padded panel as primary image ("extend the room into the blank
  paper, keep everything drawn unchanged"). 4B q8; base and A5 LoRA both preserve the character; LoRA chosen
  (same style, 9.9–11.6 GB peak vs 12.4). ~15–28 s per image. Run 20261214-105742-007-finish (198 s, 8 images).
  Side effects: p3 got a city skyline inside the room behind the duo; p1's view becomes a big window (good for balloons).
- Tone, three tries (`scripts/tone_match.py`):
  v1 full Lab-L histogram matching to the reference crops, strength 0.8: tone_dist 0.52→0.17 on p1, but it stretched
     paper grain into blotchy mottling in the empty (balloon) areas → rejected.
  v2 slope-capped LUT: blotches gone, effect gone too (tone_dist mostly unchanged or worse) → rejected.
  v3 gamma curve on drawn tones, paper range (L 82–94) protected, gamma picked per panel by tone_dist: 0.52→0.43,
     0.94→0.75, 0.72→0.46, 0.89→0.60. Denser graphite on characters, no mottling. Kept. Note the reference crops are
     dense close-ups, so tone_dist can't reach the crop-level values on panels with lots of paper.
- Finished draft `notes/figures/007-finished-vs-original.png` (my picks p1 s1/op1, p2 s2/op1, p3 s1/op1, p4 s1/op2).
  `production/007-finish.sh` reproduces it.

## 2026-12-14 ~11:30 — 007 lettered page (for the blind comparison)
- The comic repo compositor could not take 007 as is: integrated-grid-v1 needs square art and exactly one balloon of
  <=12 words per panel with no captions (007 has 2 balloons in p1/p3, a ~31-word dragon line and a caption card);
  the legacy grid puts dialogue in a strip above the art and needs `npm install` (not run). Not touched.
- `scripts/letter_page.py` + `production/007-lettering.yaml`: letters over the art in the original 2x2 3:2 layout with
  the compositor's own assets (Comic Neue, brand ink/background, the integrated balloon path from studio.mjs,
  series footer). Dialogue copied word for word from the published page, all caps, emphasis bold+underlined.
- Iterations: text overflowed the balloon's rounded top (wrap at 80% of the balloon width, +2.1 lines padding);
  p3 dragon balloon hid his horns (per-balloon font_scale 0.80, nudged up).
- Output `notes/figures/007-local-lettered.png` (3072x2048), `-vs-original.png`, and a 390 px preview in runs/007-lettered/.

## 2026-12-14 ~12:15 — 007 v2: background detail (gap 2), stacked balloons, better tails
- Anuj: cloud use for data cleanup/orchestration is fine; the goal is that generation runs locally. Clarified what ran
  where: every 007 pixel is local; panels 1/2/4 from 4B + A5 LoRA, the two-shot from stock FLUX 3 (no LoRA of ours);
  A5's training data is mostly cloud teacher images; the audit used Claude Haiku via OpenRouter.
- Panels 1 and 4 regenerated (`production/007-lgtm-v2.yaml`, run 20261214-114439-007-v2-screens, 8 images, 212 s) with
  viewer-facing blank screens; picks s2/s2, outpaint (p1 at 0.68 for headroom after 0.80 left the ears under the
  balloons; p4 at 0.76) + tone. Screen rectangles measured from dark connected components.
- `scripts/letter_page.py` v2: screen overlays (Menlo, softened), whiteboard flowchart drawn in ink, stacked balloons
  (one bubble per paragraph, shrink-wrapped, chained, merged outline), curved wide-based tails replacing the needle
  tails (Anuj's feedback). Spec `production/007-lettering-v2.yaml`; all words from the published page.
- Output `notes/figures/007-local-lettered-v2{,-vs-original}.png`. Still missing vs original: mug/book/poster labels,
  sticky note; the whiteboard's DEPLOY row is hidden behind the panda.

## 2026-12-14 ~12:10 — Local judge + iteration loop (Anuj: "build the judge", then a loop that uses both models)
- Anuj flagged balloons covering characters → automatic placement needs character boxes → the judge supplies them.
- Candidates (all Apache-2.0, MLX 4-bit, downloaded with Anuj's OK, ~14 GB): InternVL3.5-1B (1.1 GB), Qwen3-VL-2B
  (1.8), MiniCPM-V-4.6 (2.2), Qwen3-VL-4B (3.1), Qwen3-VL-8B (5.8). `pip install mlx-vlm==0.8.4` (dry run first: adds
  packages only; mlx/torch/transformers unchanged; mflux still runs).
- `scripts/judge.py`: checklist (same SYSTEM/SCHEMA/flags_of as the cloud audit), locate (body + head boxes),
  yesno. Calibration set (seed 7): 25 published crops (on-model → any anatomy flag is a false alarm), 25 cloud-flagged,
  25 cloud-clean teacher cells, 6 human-rejected, + 25 A5 eval two-shots for left/right locate.
  Queue `scripts/queue_judge_bakeoff.sh`, table `scripts/judge_table.py`.
- Smoke (n=4): InternVL3.5-1B 1.2 s/img, 2.3 GB, parses fine, but flags EVERY image (false-alarm rate 1.0: it answers
  "every arm ends in a hand: false" almost always) and its locate invented a dragon in a panda-only panel.
- `scripts/letter_page.py`: `speaker:` balloons are auto-placed (grid search over x/y/width/font; character boxes from
  the judge are hard no-go zones, screens/whiteboard soft); tail aims just above the speaker's head.
- `scripts/iterate.py`: instruction loop (generator/editor = 4B + A5 LoRA; judge = VLM): each instruction → action
  (shrink/zoom/move/face/edit) + check (box area/shift or judge yes/no) + guards (no new anatomy flags, identity drop
  ≤ 0.05); K candidates per round, up to R rounds; full log in loop.jsonl.

## 2026-12-14 ~12:50 — Lettering v3: balloons placed automatically from the judge's boxes
- Bake-off partial: Qwen3-VL-4B is the only model that parses 100% with a sane false-alarm rate (0.32 on published
  crops, mostly "dragon human-like hands"); 2B over-flags (1.0), InternVL-1B flags everything, MiniCPM-V-4.6 thinks
  instead of answering (prefill fix added to judge.py, rerun pending). 8B running.
- letter_page auto-placement iterations: heads + other balloons are hard no-go, loose body boxes soft (40×), tail
  path through props/other characters penalised, longest speech placed first, two-speaker panels get soft lanes
  (each balloon stays on its speaker's side so tails don't cross), shrink-wrapped single balloons.
- Panel 3 re-outpainted (scale 0.82, anchor b, seed 1, 57 s/img while the bake-off shared the GPU) for headroom;
  whiteboard overlay rescaled (x .250 y .430 w .238 h .254).
- Result notes/figures/007-local-lettered-v3.png: no balloon covers a character. Remaining: panel-3 panda tail crosses
  the whiteboard; "OUT," orphan line in the dragon's first bubble; panel-2 tail is long.
- 8B finished: 6.0 s/img, 6.4 GB, false alarm on published 0.16 (4B: 0.32), flags only 8% of cloud-clean, but catches
  52% of cloud-flagged (4B 56%) and 2/6 human rejects. Locate L/R 0.95 for both. Bake-off wall 595 s for the 8B;
  system swap peaked at 12.4 GB (other apps open). Table: notes/figures/judge-bakeoff.md.
- Placement fixes: tail picks the cleaner of "above head" / "beside head" (panel-3 panda tail no longer crosses the
  whiteboard); layout re-wraps narrower to avoid one-word last lines ("OUT,"). Panel-2 tail length left as is.
- MiniCPM-V-4.6 rerun with answer prefill queued.
- MiniCPM-V-4.6 rerun (prefill): 1.5 s/img but parse 0.40, L/R locate 0.25, false alarm 0.80 → dropped. Loop trial 1 started (runs/loop-trial1).

## 2026-12-14 ~12:40 — Loop trial 1 (runs/loop-trial1, figure notes/figures/loop-trial1.png)
- Panel 3 duo; judge Qwen3-VL-4B; editor 4B + A5; 2 candidates × 2 rounds; 192 s wall, 15–22 s per edit, mem 19.8 GB.
- "make the panda a little smaller": both candidates PASSED — but wrongly: shrink+outpaint scales the whole scene, so the
  dragon shrank too. The check only measured the panda's box. Fixed the check: with two characters it now requires
  the size change relative to the other character (relative_ratio). The action needs a per-character method.
- "turn the dragon to face right": 0/4. The edit model barely changed the dragon; the judge correctly said "no" every
  time. One candidate added a second dragon; the checklist guard caught it ("dragon=2"). Guards and judge behaved;
  the editor is the weak part for pose changes in a two-shot.

## 2026-12-14 ~17:15 — Loop trial 2 (pass rates) and 2b (stricter guards)
- iterate.py routes: two-shot size/move → cut-out, rescale/shift, paste, editor blends; pose → FLUX 3 re-draw with
  judge boxes as bbox layout + judge scene description + direction-matched profile ref (mirrored when the judge says
  it faces the other way; cached in data/refs/facing/); `--independent` for pass-rate runs.
- Trial 2 (judge 4B, 13 instructions × 3 panels, 2 cand × 2 rounds; table notes/figures/loop-trial2.md, sheet
  notes/figures/loop-trial2.png): judge-accepted 11/13 instructions. scale 3/3, zoom 1/1, move 1/1, edit 5/5,
  face 1/3 (1/12 candidates). Gen 15–21 s per edit, 45–50 s per FLUX 3 re-draw; ~7 min per panel.
- My visual review of the accepted images: 7 clean. Defects the 4B judge missed: move-panda-left has a pasted
  rectangle seam; dragon-bigger left a stray cut line on the whiteboard; "remove the laptop" also removed the monitor
  (over-edit). Face-left panda really faces left, but the FLUX 3 re-draw changed the whole composition (much closer
  framing) — layout boxes did not hold. Face-right dragon: one candidate did turn, rejected by identity (−0.11).
- Guard test: 4B answered "no" to every compare/seam question (useless). 8B: two-image compare caught the over-edit
  and passed a clean edit; seam question caught 1 of 2; object inventory (list objects, then yes/no each) caught the
  missing monitor.
- Trial 2b: judge 8B + guards (compare / lost objects / seam for composites), feathered paste mask, identity limit
  0.12 for re-draws. Running.
- Trial 2b result (notes/figures/loop-trial2b.md, loop-trial2b-check.png): "remove the laptop" now correctly rejected
  4/4 (monitor lost); "dragon surprised" correctly rejected (whiteboard erased). But the 8B's object list put a
  phantom "window" in the duo panel and later answered it missing → ~9 good duo candidates rejected (move-left 0/4).
  FLUX 3 re-draws for "face": compositions and paper tone change (not usable); "dragon face left" was a bad test
  (already facing left); one panda "left" pass was really 3/4 front (judge false pass).
- Probe (notes/figures/probe-crop-turn.png): edit only the character's crop (4B + A5 + mirrored profile ref), paste
  back feathered → 6/6 turned per judge and by eye; layout, other character, props untouched. Panda lost its
  smile/thumbs-up in the turn.
- Trial 2c: crop-turn route for "face"; lost objects must be confirmed by a two-image question; other-change guard
  back on for face; identity limit 0.08.
- Trial 2c result (notes/figures/loop-trial2c.md, loop-trial2c-check.png; 24 min total, edits 15–26 s, crop-turns
  5–12 s): judge-accepted 10/13. My review of the accepted images: 8 clean; "dragon face left" on p2 is a non-test
  (already facing left); move-panda-left has a small cut stub at the whiteboard edge (seam guard missed it).
  Duo "dragon face right" now works (crop-turn, layout intact) but the dragon came out lighter-toned and lost the
  raised finger. Correct rejections: dragon-surprised (whiteboard erased, 4/4), remove-laptop (monitor removed, 4/4).
  Panda face-left: turned for real, layout intact, rejected for losing the chair back (true) and identity −0.09..0.10
  (profile shows one lens/one eye patch) — defensible but strict; gesture (thumbs-up, smile) lost.
  Phantom "window" still caused 1 false rejection even with the two-image confirm.
- Open: editor lightens tone (run tone_match after each accepted edit); turns drop gestures/expression; seam stubs;
  instruction set needs ~30 cases with real (not already-satisfied) targets.

## 2026-12-14 — loop trial 3 (32 real-change instructions), Codex review, fixes, check-in
- Fixes before trial 3: tone-match after every editor call (gamma on Lab L, paper protected, matched to the edit's
  input; tone dist 0.87→0.68, 0.72→0.35 in smoke); pose-preserving crop turns (judge describes expression + hands,
  restated in the prompt; raised finger survived); seam guard asked on a close-up of the touched region.
- Tried and reverted: GrabCut silhouette paste + OpenCV Telea inpaint + close-up blend for two-shot moves. Worse
  (duplicated laptop, smeared whiteboard frame) and every guard passed it.
- Trial 3 (4 panels, 32 instructions, 90 candidates, 2 cand × 2 rounds, ~105 min): judge accepted 20/32
  (scale 5/5, zoom 1/4, move 2/2, turn 3/5, edits 9/16). Table: notes/figures/loop-trial3.md.
- Visual labels for all 90 candidates (mine, from 330 px contact sheets): notes/figures/loop-trial3-human.jsonl.
  Judge vs labels: 32 judge passes, 28 good (precision 0.88); 43 good candidates, 28 passed (recall 0.65).
  False passes (4): two two-shot moves (whiteboard-frame stub; doubled laptop) and two no-op turns (p1 panda already faced right).
  False rejects: zoom (books cropped by design), "add plant" (other_change), objects reported lost that were there.
  Biggest true failure: every whole-panel edit on the two-shot erased the whiteboard (16/16; guard caught all).
  Editor zoom on single panels = extreme close-ups (8/8 bad).
- Outside-region pixel metrics (scripts/region_diff.py): edge-change mean outside the character separates the
  whiteboard-erasing edits (0.82–1.50) from good expression edits (0.29–0.41); useless for layout ops (outpaint
  changes the whole frame) and turns (already local).
- Codex (codex-cli 0.177.3, read-only) reviewed notes/plan-loop-fixes.md → notes/codex-review-loop-fixes.md. Agreed
  order: label → calibrate → restore pixels → narrow blend → objects → per-type metrics with held-out set. Its bug
  findings fixed (pose cache digest, instruction-object matching, chained baselines). Disagreed on uploading
  weights; kept (Anuj asked to check in models).
- Fixes after labels (smoke 4/5): --restore pastes the source back outside the head box (expressions), the removed
  object's box (judge object_box) or the composite region; single-panel zoom = deterministic crop; inventory and
  lost-object answers confirmed on a crop of the object's box ("window" dropped); gesture guard on the crop;
  turn check also needs a two-image "turned more toward <side>"; "add …" exempt from other_change. A start-image
  "already facing" pre-check was tried and dropped: the judge said the p4 panda already faced left (it didn't).
  Smoke: two-shot smile keeps the whiteboard; p4 laptop removal keeps the monitor; p4 turn keeps the thumbs-up.
- Check-in: local git repo (code + notes; images/datasets/weights excluded). LoRAs A0–A5 + configs uploaded to
  private HF repo <personal>/dpvd-lora.
- Trial 4 queued: the same 32 + 12 held-out instructions (notes/figures/loop-trial4-heldout.txt), --restore.

## 2026-12-15 — loop trial 4 (32 tuned + 12 held-out instructions), visual labels, follow-ups
- Trial 4 (--restore, all trial-3 fixes; 96 candidates): judge accepted 40/44. Visual labels for all candidates:
  notes/figures/loop-trial4-human.jsonl; table notes/figures/loop-trial4-vs-human.md.
- Instruction level (accepted image good by eye): trial 3 18/32 → trial 4 28/32 on the same set; held-out 10/12.
  Candidate level: judge precision 0.92 (67/73), recall 0.88 (67/76) (trial 3: 0.88 / 0.65).
  By type, tuned set: scale 5/5, zoom 4/4 (crop), edits 15/16, turns 3/5, two-shot moves 1/2 good of 2 accepted
  (move precision 0.25 at candidate level).
- Remaining failures: two-shot moves leave whiteboard-frame stubs / redraw the laptop (judge passes them);
  "add a mug" on the two-shot erased the whiteboard (no restore region); no-op edit passed ("look sleepy" on an
  already eyes-closed dragon); turns often falsely rejected by the "turned more" compare; "stop sweating" 0/4 (editor).
- Follow-ups (smokes 6/7): add-object restore from the place noun (judge object_box("desk"), region extended upward)
  → mug added, whiteboard kept. Two-image "visible change" check for edits: did NOT stop the sleepy no-op (8B says
  yes). Two-image "background broken" compare on the touched region: never fired, stubs still there. Outline-masked
  paste (GrabCut ∩ box): worse (doubled laptop, invented window); removed.
- Decision: two-shot moves are flagged needs_review on accept; in chained runs the loop stops and saves
  held-for-review.png (Codex review 2: make the flag a real gate; remove the failed GrabCut option). Codex review:
  notes/codex-review-trial4.md.
- Open: two-shot moves (needs a better local method than cut/paste + whole-panel blend, or human review);
  no-op detection; turn check too strict; expressions the editor can't do (sweat removal).

## 2026-12-15 (later) — fixes-2: turns, no-op edits, two-shot moves (plan + Codex review first)
- Plan: notes/plan-loop-fixes-2.md; Codex review: notes/codex-review-loop-fixes-2.md (agree on all three, with
  changes: calibrate before gating, "already satisfied" is a logged hint not a stop, don't require both-orders
  agreement unless it helps, keep the move review gate). Difference-matte idea reviewed separately
  (notes/codex-review-diff-matte.md: treat the matte as a proposal, watch props, fail closed).
- ~~SUPERSEDED (calibration ran on the 4B judge, see the correction below)~~ **Turns** (scripts/turn_calibrate.py, judge only, 28 labelled candidates of trials 3+4): no variant beat the current
  check (full-panel "facing" yes/no AND "turned more" compare): crop yes/no, crop compare, both orders, ORs all
  ≤ 16/28. other_change asked on a context crop never fired (missed the ghost plant) → kept full-panel.
  4 of the 5 "false rejects" were panda-p1 turns where the start already faces 3/4 right; two of them are
  byte-identical to trial-3 images I had labelled bad → my labels are inconsistent there; marked ambiguous in
  notes/figures/loop-label-audit.jsonl (22/24 duplicate images labelled consistently).
  Only change: turn identity limit 0.08 → 0.15 (good turns 0.007–0.139; bad turns were all caught by other guards).
- ~~SUPERSEDED (calibration ran on the 4B judge, see the correction below)~~ **No-op edits**: in-region pixel change (scripts/noop_metric.py: |ΔL| minus median, Sobel edges, inside the
  restored region) does NOT separate no-ops from small real edits (sleepy no-ops 0.71/1.13 vs "angry" 0.72, closed
  eyes 0.83). Judge variants on head crops (scripts/edit_calibrate.py, 56 expression edits): the current check
  (yes/no AND two-image "is that change clearly visible") is best, 43/43 on non-collateral cases; it rejects both
  trial-4 sleepy no-ops. Judge is deterministic (scripts/judge_repeat.py: 16/16 identical answers, two loads), yet
  smoke 6 logged visible_change=yes on the byte-identical sleepy images — most likely the check then saw the
  pre-restore image (unverified). Added a logged edit pre-check ("start already satisfies?"), not a gate.
- **Two-shot moves** (notes/figures/move-exp.md, 3 instructions × 4 seeds, close-up labels): blend 4/12 good;
  remove-then-paste 0/12 (rectangle carries the laptop while the plate keeps it → doubled laptop; re-pasting the
  other character's box brought back the dragon's old arm); difference matte v1 0/12 (white face on white wall,
  ghost laptop, chair left behind; removing the dragon makes the editor substitute a panda / t-shirt dragon);
  v2 carrying the character's chair + laptop 0/12 (desk slice carried → stepped desk; ear clipped). The judge
  passed 23 bad move candidates across methods. Decision: keep blend + human-review gate for two-shot moves.
  Count guard kept, limited to countable props (caught 1 doubled laptop + 1 lost chair, missed 4 doubled laptops).
- Trial 5 running: the trial-4 set + 9 new held-out-2 instructions (scripts/queue_loop_trial5.sh), move=blend.

## 2026-12-15 (later) — correction: the calibrations used the wrong judge; trial 5; fixes-2b
- **Mistake:** the calibration scripts called `Judge()`, whose default in scripts/judge.py was Qwen3-VL-**4B**; the loop
  uses **8B**. Every conclusion in the entry above about turns, no-op edits and "judge context dependence" came from the
  wrong model (4B outputs archived in runs/calib-4b/). Fixed at the root: `Judge` has no default model any more; the
  loop and calibrations share `judge.LOOP_JUDGE`; calibration logs print the model id. Codex reviewed the scripts and
  conclusions (notes/review-request-fixes-2b.md → notes/codex-review-fixes-2b.md) and the code diff
  (notes/codex-review-fixes-2b-code.md). Rule for later: check that model/config in an offline calibration equals the
  loop's before reading results.
- **8B results:** deterministic (same inputs → same answers, two loads, any call order); the sleepy no-op gets
  visible-change = yes on full panels in isolation too (the smoke-6 "mystery" was the model mismatch).
  Turns: the direction check has 0 false rejects on 22 non-ambiguous candidates; loop false rejects come from
  other_change (dragon-p2) and the identity limit (raised to 0.15). Expression edits: visible-change on HEAD crops +
  full yes/no = 43/43 on non-collateral cases and rejects both sleepy no-ops (only 2 no-op examples → validating).
- **Trial 5** (blend moves, all fixes-2 changes; labels notes/figures/loop-trial5-human.jsonl, 112 candidates, 80 by
  byte-identical carry-over from trial 3/4 labels; metrics notes/figures/loop-trial5-metrics.md): tuned 26/29,
  held-out-1 13/14, held-out-2 6/9; candidate precision 0.91, recall 0.90. Not a clean before/after vs trial 4
  (Codex): it adds held-out-2 and the review gate and changes guards. Failures: sleepy no-op accepted (8B full-panel
  compare), "remove the mug" 0/4 (inventory says "cup"), "remove the monitor" 0/4 (two monitors, smeared), two-shot
  moves (held for review, both bad), dragon-p2 turn (other_change), sweat removal. Label audit: panda-p1 turns
  marked ambiguous (my trial-3 and trial-4 labels disagreed on byte-identical images).
- **fixes-2b code** (Codex-reviewed): head-crop visible-change for expression edits; "remove the X" falls back to
  judge.object_box(X) for the restore region and exempts inventory objects overlapping it (IoU > 0.3) from
  lost_objects; give_up logs already_satisfied only when the start pre-check said yes AND no candidate showed a
  visible change. Validation queued: scripts/queue_val_2b.sh (4 no-op instructions + mug/monitor + controls).
- **fixes-2b validation** (runs/val-2b, labels notes/figures/val-2b-human.jsonl; Codex verified counts + 8B judge in
  notes/codex-review-val-2b.md): no-op instructions (start already shows it: sleepy, close eyes, worried, smile) 10
  candidates, all unchanged by eye, judge passed 7 → every no-op instruction still ends "accepted"; head-crop
  visible-change rejected 3/10 and caused 0 false rejects on 18 controls (17 good, all passed). No-op detection stays
  OPEN (8B judge limit); the start pre-check said "already satisfied" for all 4 no-ops but also for mug removal / frown
  here and several real edits in trial 5 → logged only. "remove the mug" fixed by the object_box fallback (2/2 good,
  trial 5: 0/4). "remove the monitor" 0/4 (editor smears one of two monitors).

## 2026-12-15 (evening) — layered panels: plan, Phase 0–2 (Anuj: "should we use a different base model or train at the encoder level…" → layers instead; "yes" to plan + Codex)
- Diagnosis given to Anuj:
  - the remaining failures are mostly 4B edit and layout limits;
  - data (captions, teacher flaws) is the biggest fixable cause;
  - training is least likely;
  - the eval had process faults (wrong judge model, my labels, small sets).
  Recommended against a new image-only or encoder-level model (≈300 images is far too few). Proposed layered panels
  instead: plate + RGBA character layers, with moves and removals done as layer operations.
- Plan notes/plan-layered-panels.md. Codex: AGREE WITH CHANGES (blind controls, fail-closed mattes, same-start
  comparison, layer schema, no "exact no-op" overclaim), all adopted.
- **Phase 0 (mattes):**
  - border flood-fill fails on the dragon: whisker loops enclose background;
  - the grey key bit holes in the grey laptop;
  - a green chroma key works 8/8: the model keeps the characters monochrome on #00ff00; despill to grey.
- **Phase 1 (coherence, blind sheet, my labels):**
  - controls 3/3;
  - FLUX 3 plate + layers with no harmonize 2/2;
  - harmonize band 1/2, wide 0/2;
  - 4B+A5 plates 0/6 (photographic: the LoRA style doesn't hold without characters).
  Bug caught: the layer tone gamma pinned at 1.8 (v1 archived). Codex review of the Phase 1 code made me fix the restore
  masks (contact shadows), the plate prop check, double alpha and the wide margin before the run.
- **Phase 2 (moves, same locked start, blind):**
  - layers, no harmonize: 3/3 good;
  - blend 0/12;
  - layers + band harmonize 0/12.
  The 8B judge passed all 27. Codex reviewed the code (fix: report 1-vs-1 as well as per-candidate rates) and verified
  the results (CORRECTIONS: all were caveats, now recorded in notes/figures/layers.md).
- Takeaways for the article:
  - deterministic layer ops beat every editor-based move;
  - every 4B "harmonize/blend" pass adds halos or washes that the judge cannot see.
- Next: Anuj's labels on runs/layers/phase1/blind-sheet.png (go/no-go), then a second scene before Phase 3 (layer-local
  edits and removals, iterate.py integration).

## 2026-12-16 — layered panels, second scene (Anuj: "proceed with second scene without my labels")
- **Plan:** a second scene unlike P3 (sides mirrored, standing panda, wall screen, pointing across the gap), 6 move
  instructions. Codex: AGREE WITH CHANGES (sheet exit code, target-rule evidence, `masks()` default size). Applied.
- **Built:**
  - `layers_phase1.py --scene` (P3 constants become a YAML; P3 stays the default);
  - `layers.py refs --target/--prefix`;
  - scripts/queue_layers_s2.sh, scripts/blind_steps.py, scripts/check_layer_exact.py.
- **What broke, in order:**
  1. **Floating panda.** Head-matched placement put a full-body panda layer above the floor line, and cut the dragon's
     chair 5 px above the frame bottom. Blind S2 Phase 1 came out 0/2 layered vs 3/3 controls. Fix: `fit_bottom`
     scales the layer about the head top until it runs off the frame like the target figure. Re-labelled 1/2, not blind
     and post hoc, as Codex required in the report.
  2. **Ghost chair back in 2 of the 6 S2 layer moves.** I first blamed the matte. Wrong: no layer has alpha there.
     `--restore` pasted the start back outside the judge box, and the judge box misses the chair back. The same bug
     left a faint streak in P3's Phase 2 layer moves that I had labelled good. Fix: restore to the moved layer's alpha
     bbox (old ∪ new) + 4σ. The exactness check is now 0 for all 9 candidates in both scenes.
- **Result:**
  - S2 layer moves: 6/6 (v2; 4/6 blind before the fix).
  - S2 blend: 0/24.
  - The judge passed 13 of the 24 bad blend candidates.
  - Across both scenes, layer moves are 9/9 exact and good; the loop's blend is 0/36 on layered starts.
- **Open:**
  - Anuj's P3 Phase 1 labels.
  - A pointing gesture doesn't follow a move (story risk, not pixels).
  - Contact shadows are still absent.
  - Plates need a tone guard: gamma 1.6 made one plate look pasted.
  - Then Phase 3 (removals and expressions on layers): separate plan + Codex review.

## 2026-12-17 — layered panels, plate tone guard
- Anuj on the P3 Phase 1 blind sheet: "looked fine" (whole sheet, no per-tile labels; mine were 6/15). Recorded as
  sheet-level in notes/figures/layers-phase1-anuj.jsonl.
- Plate tone now matched on the background only (outside the target's character boxes). Whole-image matching had
  darkened empty plates to make up for the characters they don't have. Background tone 4/6 coherent vs 3/6; the one
  flip is the S2 plate that looked pasted (gamma 1.6 → 1.35). Placement unchanged; one plate identical (tie).
- The pre-registered guard (0.80–1.25) would have dropped that very plate and another coherent one: kept as a logged
  diagnostic, not re-tuned on 6 plates. Codex reviewed plan, diff and results.

## 2026-12-17 — layered panels Phase 3 (removals, expressions, one gesture)
- Removing a character by dropping its layer: 4/4 good, exact, deterministic. Blend (current loop): 5/16, with
  faceless/headless leftovers and doubled chairs. Catch: the layer carries its props, so "remove the dragon" also
  removes his chair; blend's empty chair is arguably the better reading.
- Expressions on a layer lost at first (7/16 vs 13/16). Most failures were a washed-out figure: the edit was tone-
  matched to the whole green-key image, which is mostly key, so it was lightened every time (gamma 0.70–0.85).
  Matching on the character's own pixels (post hoc v2) fixed the wash: 12/16. Blend still edges it (13–15/16),
  mostly on P3 "surprised" where two seeds just don't read as surprised.
- The judge cannot score a character removal: its checks expect both characters. A removal-aware offline re-score
  with the same judge calls passes either 1/20 (a bad one) or 17/20 (7 good, 10 bad). No loop change; removals stay
  human-reviewed. Judge also passed P3 "surprised" layer edits I labelled not surprised.
- My own labels: relabelling the 20 blend candidates blind gave 18/20 agreement; "surprised" calls are the noisy ones.
- Codex reviewed plan, diffs and results at each step (verified, no corrections on the results).

## 2026-12-17: loop route + expression detail prompt (Codex-verified)
- Layer route wired into the loop (`--move-method auto`, opt-in; default blend unchanged, regression pixel-exact).
  Moves/resizes/removals go to layers and are HELD for review; edits go to blend; after a blend edit, layers are
  disabled. P3 chain of five steps 5/5 good, every held manifest recomposes exactly. S2: the blend fallback move after
  a smile is bad and the judge passed it; the hold caught it. Rule: layout ops first, expressions last.
- Reference images for "surprised" were not possible: the two approved `dragon-3q-startled` images are not surprised.
  Instead a fixed feature description in the editor prompt (`--expr-detail`): surprised 13/16 vs 7/16 without it
  (same seeds, one blind relabel of all arms), smile unchanged 16/16. Expressions stay on blend. The judge cannot
  score surprise (0/4 pass on a 4/4-good arm). Rater drift vs my Phase 3 labels noted.

## 2026-12-17: findings.md; 007 lettering v4 (Codex-reviewed)
- notes/findings.md written: a per-stage digest of this journal and notes/figures (Codex verified every number).
- 007 v4 (`production/007-lettering-v4.yaml`, plan notes/plan-007-lettering-v4.md): the prop text of the published
  page where our art has the prop: "DEBUG / SLEEP / REPEAT" mug (p1), "COMPOSE / DON'T / COMBAT" mug (p2), a sticky
  note "FIND THE HALLUCINATED VARIABLE" on the code screen (p1), and the whiteboard's DEPLOY row (it was drawn in ink
  over the panda's black ear, so it vanished; the board is now shorter). New `label` (ink multiplied onto the prop)
  and `note` overlays in letter_page.py. Balloon placement byte-identical to v3. Not possible without new art: book
  spines (our books show page edges), the poster (p2 has no wall), p3 books, p4 mug.
- Eval dataset uploaded (Anuj: "Full set, private"): private HF dataset <personal>/dpvd-eval, 1,044 files, 1.26 GB
  (labels, the 654 labelled images, blind sheets/keys, layer manifests + sources, eval prompts/scores, refs, queues;
  README with label provenance; MANIFEST.jsonl with sha256). Verified after upload: private = True, every manifest
  file present with matching size and sha256 (1,047 remote = 1,044 + README, MANIFEST, .gitattributes).
  Run runs/20261218-063656-hf-eval-upload, 175 s. Codex pre-upload check: notes/codex-review-hf-eval.md.

## 2026-12-18 — Layered production panels: make_layered.py screen
- `scripts/make_layered.py` (opt-in) builds target + control, green layers (4 seeds), automatic pick, FLUX 3 plates,
  compose, exactness check, blind sheet. Plan + 3 Codex reviews in notes/plan-layered-production.md.
- Pick rules v1 rejected all 16 labelled-good P3/S2 seeds (calibration); v2 (interior residue, own-vs-other identity,
  DINO mirror facing) passes 15/16, the reject being a horn-tip crop I had missed.
- Screen (S3, S4, S5, specs fixed before running): S3 and S5 layered, every manifest exact; S4 not layerable (dragon
  interior residue 0.55–0.84% vs 0.5%; limit not loosened after the fact). Blind sheets: all tiles coherent, but the
  S3 picked panda layer has an Apple logo on the laptop (pick rules don't check logos) and S5's dragon is squat.
  Canon gate not met.
- Bug found by the S5 loop check: single-character panels ran the whole-panel outpaint while logging "layers";
  fixed, rerun shows layer moves, held, exact.
- Post-hoc: laptop pose text now asks for a blank lid; S3 rerun in runs/layers/prod/screen-v2.
- Screen v2 (S3): blank-lid pose text removed the logo on all 4 panda seeds (picked seed: faint round mark only);
  layered and exact.
- Pick validation (6 hard panels, my labels committed before the pick): 18 true accepts, 4 false accepts (wrong
  facing from my own spec text, a cut-off torso, missing spectacles, and one my-label error), 6 false rejects (all
  dragon: residue 4, horn tips at the top edge 2), 7 true rejects. The residue limit fails 16/28 dragon vs 0/28
  panda seeds: it is why S4/S11 are not layerable. Loop ops all layer ops and exact. Proposals: derive layer facing
  from the target, judge canon list on layers, dragon residue fix, plate/layer prop ownership.

## 2026-12-18 — Pick rules v3 (Anuj: "go ahead")
- Found that the green "residue" gate measured spill the matte's despill already removes (0 visible green on every
  layer), and was the reason S4/S11 were not layerable. Replaced by a visible-green gate on the composited layer.
- Facing now flips layers when ≥3 of 4 seeds clearly disagree with the target (S6 pandas fixed by mirroring).
- Judge canon gates calibrated before use: glasses (1/1 caught, 0 false alarms) and logo (5 real logos caught incl.
  3 I had missed, 0 clear false alarms). Wings/clothing logged only (no negatives).
- Preflight: a pose that sits/leans must declare its support in the layer props or plate_props (S9 now refused).
- Fit on old labels: TA 27 / FA 5 / FR 2 / TR 1. Fresh test S12–S15 (labels before the pick): TA 19 / FA 3 / FR 1 /
  TR 1; all 4 layerable, exact; the 3 false accepts are one gesture mismatch (S14 dragon raising a claw instead of
  pointing). Pose/gesture/head/cut-off torso stay human checks on the pick sheet.

## 2026-12-18 — First real episode through the Stage 4 route: "Context"
- Anuj corrected my first ideas: "dragon is a wiser one, panda is the junior". Pitches now follow the published shape
  (Panda claim, Dragon question, Panda doubles down, Dragon reframe). He picked "Context".
- The template caught a script problem before any art: Dragon's closing line wrapped to 4 lines at the fixed 85px font, and the balloon area only holds 3. Anuj chose "Reading isn't understanding. We've all read the docs."
- Codex was the independent reviewer for brief, research, story and art plan. Round 1 passed brief, research and story, and sent the art plan back. It asked for evidence of the p4 wrap and pointed out that `bg_ref_box` doesn't reserve the balloon area (it only crops the plate's background reference). Round 2 passed all four. Receipts are in the episode's `reviews/` and `pipeline.py check --through art_plan` passes.
- Staging: single-character panels P, D, P, D in proven poses (chair+laptop, mug, bean bag+laptop, arms crossed); no gestures.
- Run: the pick matched my pre-pick labels at TA 14 / FA 0 / FR 1 / TR 1.
  - The logo gate caught the Apple logo on p3 s1.
  - The FR is p4 s3, rejected on matte.
  - All 4 panels were layerable and every manifest is exact.
- Export measured two balloon overlaps:
  - p1: the Panda head reached 0.36, under a balloon that ends at 0.41 (7,972 px).
  - p4: the Dragon horn tips (736 px).
  - The targets placed the figures higher than "lower half". Single panels have no bbox, so the bbox-top guard never applied.
  - Fix: one layer-exact loop edit, "a little smaller" (0.85 about the feet), on each, as corrective attempt 1. Overlap is now 0 px. Tail anchors were moved to the measured head points.
- The renderer centres text vertically. p1's wide first line touched the balloon curve, so I took the largest legal box: x 0.03, y 0.03, w 0.94, h 0.399.
  - The height is 0.399 and not 0.40 because 0.03 + 0.40 evaluates to 0.43000000000000005, which fails studio's `> 0.43` check.
- An unreviewed proof render (`runs/stage4/episodes/2026-12-18-context-proof`) was shown to Anuj with the 4 pick sheets. The real render waits for the artwork gate.
- Revision 2: Anuj rejected the single-character proof ("each panel has just 1 character") and chose 4 panels with both characters in each.
  - Two-shots with bboxes: the figure tops landed on the bbox tops (Dragon about 0.47, Panda about 0.52 to 0.55).
  - 0 px balloon overlap on every panel, and every tail within 0.03 W of its speaker, with no loop edits.
  - Pick vs my labels: TA 29 / FA 0 / FR 1 (p4 dragon s3, matte) / TR 2. Both TRs are laptop-lid logos caught by the canon logo gate.
  - Codex first asked for r2 art at the art-plan gate. I pushed back that it is a pre-generation gate, and it passed with clearance deferred to the artwork review.
  - The proof (`runs/stage4/episodes/2026-12-18-context-r2-proof`) was shown to Anuj.

## 2026-12-19 — CORRECTION: A4/A5 caption records point at the wrong source for 123/365 images; guide + repo restructure
Found by Codex while it verified `docs/GUIDE.md`. I verified it independently:
- Method: I hashed each `train/data-A4/<image>.png` against `data/captions-A4.jsonl` `source`, which matched for 242 and **mismatched for 123**. I then hashed it against every teacher cell.
- All 123 are real teacher images whose record names the same-named **Hunyuan** cell. The true sources are Nano Banana 3 (105), FLUX 3.1 (9) and Seedream (9). Example: `t-flux31-b02-dragon-turnaround__c3` → `openrouter-tencent--hy-image-v3.5-preview/...`.
- Cause: cell filenames repeat across teacher models, and the A4 build looked sources up by filename.

What this affects and what it doesn't:
- The trained pixels were the right images.
- A5's audit-driven drops and view rewrites for those 123 were decided from another image's audit.
- Codex's re-application with the correct mappings gives 95 drops and 49 rewrites, instead of 98 and 53, with 33 inclusion decisions changing. That recount is not re-run by me.
- **A5's measured scores stand. The attribution "caption truth caused the A5 gain" (entries of 2026-12-14) is not established.** The class nouns changed in the same run.
- Open: fix the mapping, rebuild data-A5 and retrain.

Same session:
- `docs/GUIDE.md` (the complete guide), plus `README.md`, `scripts/README.md`, `notes/README.md` and `requirements.txt`.
- The research reports moved to `docs/research/`.
- `scripts/paths.py` added: `DPVD_PYTHON`, `DPVD_COMIC_REPO` (absolute-resolved). It replaces 9 hard-coded paths in 7 scripts; `fetch.sh` and `watch_results.sh` honour `DPVD_PYTHON`.
- Verified that values are equal before and after. The hookup re-export art, sha and clearance are byte-identical, the stale-review test passes, the layered check is exact, `run.py` records the same comic-repo sha, and a relative override now works.
- Plan and two Codex reviews: `notes/plan-guide-restructure.md`, `notes/codex-review-guide-restructure*.md`.
- Other guide corrections from Codex were adopted after spot checks. They are listed in `notes/codex-review-guide-restructure-results.md`: A2 row, ambiguity-excluded loop metrics, raw pick-fit counts, synthetic stale-test receipts, costs, and reversed review attribution.

## 2026-12-19 — Public-release prep: cleanup, cast refactor, A6 (fixed captions), Context r3
Anuj's request: clean up anything temporary or stale; publish this repo in the Nirmimite org, made generic enough for anyone's comic; put the train/test data and the model on Hugging Face under `nirmimite`, with nothing private committed. He also asked to "Redrain AI", which I read as retraining A5 on the corrected captions, now run as A6. On the Context proof: "the text was pretty big. It can be a little smaller. Character-wise the dragon should be a little bigger than the panda but again that is still fine."
Plan: `notes/plan-public-release.md`. Codex rated the plan AGREE WITH CHANGES (`notes/codex-review-public-release.md`); the diff reviews (`notes/codex-review-public-release-diff*.md`) are round 1 FAIL and round 2 FAIL, all addressed, with round 3 pending.

**Cleanup.** Everything was moved to `~/.Trash/comic-workflow-cleanup-2026-12-19` (16 GB+), not deleted:
- `train/out-smoke` and `train/out-A0..A4`; each `loss.html` was first copied into its run folder.
- A0–A3 training PNGs and `.mflux_cache`. Captions stay, and per-image sha256 + caption manifests are kept in `data/train-manifests/`.
- The pathtest folders and the old `runs/hf-eval-staging`.
- The HF cache dropped the out-of-scope models (FLUX.2 klein 9B, Qwen-Image-2.1, MiniCPM-V-4.6, Qwen3-VL-2B, InternVL3.5-1B), freeing 72.7 GB.

**Generic cast.** Everything character-specific now lives in `casts/dpvd/` (`cast.yaml` + `checklist.py`), read through `scripts/cast.py` and selected with `COMIC_CAST`.
- Exactly two characters are supported.
- `tests/test_cast.py` (27 checks) pins every dpvd string to the values recorded at d113661. That covers 1,536 prompt cases, 84 panel routes, 54 loop instructions, 28 score summaries and 64 A5 eval prompt/ref pairs.
- It also covers a renamed cat/owl cast, whole-word matching ("catch" is not "cat"), refusal before model load, the builder's overlap guard, and export provenance (stale sidecars, mirrored layers, edit vs placement-only loop steps).

**Export provenance.** `export_episode.generation()` now follows the actual target or layer records, through the manifest `parent` chain, instead of scanning sidecars. The edit loop logs cast + LoRA in its start record.

**A6.** A5's rules applied to the corrected sources:
- `scripts/fix_caption_sources.py` (123 sources fixed by sha256).
- `scripts/a4_prop_captions.py` (reproduces 365/365 A4 captions; 35 change on true sources).
- `build_data_A5.py --captions data/captions-A4-fixed.jsonl --dst train/data-A6`.
- Result: 270 kept, 95 dropped, 49 views rewritten, 350 images after repeats; per-image provenance is in `data/train-manifests/train-data-A6-provenance.jsonl`.
- Kept images by origin: published 40, local FLUX 21, Hunyuan 105, Nano Banana 3 95, FLUX 3.1 5, Seedream 4.
- Training started 21:56 (1,400 steps, same config as A5). Eval is at step 1320 with and without refs, against A5's exact file set.

**Comic repo.** `studio.mjs` gains a per-episode `dialogueFontPx` (integer 64–85; the default 85 renders byte-identically, checked on 12/12 files).

**Context r3.**
- 72px lettering with resized balloons, which is about 13.7px at the 390px preview, below the 16px brand rule. That needs Anuj's call.
- Panda scaled layer-exact by 0.85 in all four panels with `iterate.py --move-method auto`; the results are held for review.
- p4: every candidate failed only on the judge flag "dragon human-like hands". The Dragon layer is byte-identical and identically placed in all 9 candidates, so this is a judge false alarm. I exported the round-1 candidate with the override recorded as `needs_review`.
- The p1/p3 tail anchors moved to the measured head points. Tails end within 0.0135 W of their speaker, with 0 px balloon overlap.
- Codex passed brief, research, story and art_plan (`notes/codex-review-context-r3.json`); receipts were written and the r2 ones archived.
- Proof: `runs/stage4/episodes/2026-12-19-context-r3-proof`. Sign-off sheet: `notes/figures/context-r3-panda-shrink-signoff.png`.
- Operational note: an earlier single-panel `make_layered` check had overwritten `status.json` with only p1, so the first export skipped p2–p4. Rebuilt with `--steps check` (CPU, exact).

## 2026-12-20 — A6 result: corrected caption sources do not beat A5
- **Training:** A6 trained 1,400 steps in 159 min wall, on the first attempt. Peak swap was 12.3 GB; step times varied with a median of about 3.47 s and no sustained slowdown.
- **Eval:** at step 1320, with and without refs, on A5's exact 32-image set (both 32/32 scored).

| @1320 | single margin | Panda | Dragon | duo Panda | duo Dragon | tone |
|---|---|---|---|---|---|---|
| A5 refs | 0.349 | 0.321 | 0.388 | 0.265 | 0.303 | 0.500 |
| A6 refs | 0.340 | 0.323 | 0.367 | 0.270 | 0.233 | 0.513 |
| A5 text | 0.352 | 0.279 | 0.390 | 0.237 | 0.303 | 0.706 |
| A6 text | 0.316 | 0.287 | 0.375 | 0.280 | 0.225 | 0.711 |

- **Paired by scenario and seed:**
  - Panda: delta -0.003 without refs (A6 better 2/6) and -0.011 with refs (1/6).
  - Dragon: delta -0.034 without refs (1/6) and -0.031 with refs (2/6).
- **Visual check** (`notes/figures/A5-vs-A6-refs-s42.png`, `-s7.png`; my look, not a blind label): the two are near-identical. At s42, "dragon leans over" has wings with A5 and none with A6.
- **Reading:** the provenance fix did not help, and Dragon came out lower in both arms on this eval set. Two seeds × 3 scenarios per character cannot say how general that is, and the cause of A5's gain over A4 stays unresolved. Codex round 6 reproduced every number (PASS WITH NITS, nits applied). The cast default stays A5; A5 or A6 is Anuj's call.
- **Training configs:** paths are now relative. I checked against the mflux source: `data` resolves from the config's folder and `output_path` from the working directory. I verified that the A6 config resolves to `train/data-A6` (350 PNGs) through mflux's own resolver.

## 2026-12-20 — Context r3 through composition; release decisions
**Anuj's decisions, verbatim:**
- **A6 vs A5:** asked "What is the difference between A5 and A6?" (answered in chat; the default stays A5).
- **Hugging Face access:** "I have added the right access." The token now has nirmimite write.
- **Pick sheets and Panda shrink:** "Go ahead." For a safety check I asked him to confirm the scope; he chose "Yes, all signed off" for the four pick sheets and the shrink sheet, including the p4 override. Recorded in the episode's `art/user-signoff.json`.
- **72px lettering:** "Fine I believe we can pick this." This is an accepted exception to the 16px preview minimum for this episode.
- **Unpublished Context dialogue:** "Keep everything" in the public repo.
- **Pushing:** "Yes, push both" (Nirmimite/comic-workflow public, plus the comic repo's two commits).
- **Public data on HF:** "What is the issue if we keep the data as public? I think we can keep the data public. I don't see any harm in this. Anyone can use it. That's fine unless or until there is something proprietary or someone can misuse it." I answered with the providers' terms and held the visibility decision for him. All uploads are private until then.

**Context r3:**
- Codex Visual reviewer passed the artwork stage, 5/5 (`notes/codex-review-context-r3-artwork.json`). It verified the p4 Dragon layer is byte-identical and identically placed, and read the hands as claws.
- Real render `renders/61fcd46e59071140`, the same hash as the proof.
- Codex Layout reviewer passed the composition stage, 5/5 (`notes/codex-review-context-r3-composition.json`), with all 9 lines legible at 390px.
- `pipeline.py check --through composition` passes. Package (publishing) is untouched.

**Hugging Face:** `scripts/publish_hf.py` uploads the LoRAs + configs (`nirmimite/dpvd-lora`) and the A6 training set with provenance (`nirmimite/dpvd-dataset`). Both stay private, and every file is verified by sha256 after upload.

## 2026-12-22 — Hugging Face repos public; repo moved; test ref by tag
Anuj's words:
- "yes, updated (in right way) and commit": the repo moved to the Nirmimite layout and the registry was updated.
- "public. also fix test broke after the history rewrite": the HF repos go public, and the test gets a durable fix.

**Repo move.** The repo now lives at `~/Projects/Nirmimite/tools/comic-workflow`; the old path is a symlink.
- `scripts/paths.py` reads an optional, git-ignored `paths.local` for the comic-repo location, so the repo no longer has to sit next to it.

**Test.** `tests/test_cast.py` compared against commit `d113661`, which the history rewrite renamed (`git show` failed).
- It now resolves the annotated tag `pre-cast-refactor` (commit `4a8ceb5`), and the tag moves with any future rewrite.
- If the tag is missing (shallow clone) it stops with a hint instead of a traceback. 28/28 pass.

**HF before going public.**
- 17 edit-loop records in dpvd-eval held absolute checkout paths (79 occurrences). `stage_hf_eval.py` now makes those paths repo-relative as it stages; the manifest records the staged sha256, and the dataset card has public wording.
- LoRA safetensors metadata holds only the mflux version and model.
- The LoRA and dataset staging folders were clean, and the Hub file lists match the staged sets exactly.

## 2026-12-23 — Paper prep: 7-seed sweep of the LoRA comparison
Anuj asked whether the work is worth an arXiv paper, then: "yes, start the outline and run the extra seeds".
- **Outline:** kept with the report draft in a separate private repo (with its claims audit and venue notes).
- **Plan review:** Codex FAILed the sweep plan three times (no pixel check before pooling old seeds; partial runs could
  pass; run dir inferred; watcher/queue scorer race; unhashed `data/coverage.yaml`), then PASS WITH NITS
  (`notes/codex-review-paper-seeds-plan*.md`). Fixes: every arm regenerated fresh with all 7 seeds (no pooling); exact
  completeness gate (`scripts/check_paper_run.py`); run dir taken from run.py's own output; input sha256 manifest in
  `runs/queue-paper-seeds.log`; `eval/score.py` writes atomically under `runs/.score.lock`; the watcher skips paper runs.
- **Sweep** (`scripts/queue_paper_seeds.sh`, Trackio project dpvd-paper): 8 arms × 16 scenarios × seeds 1 2 3 4 5 7 42
  = 896 images, 06:34–17:26, every run 112/112 on the first attempt. 33–55 s/img (refs runs 61–78 min, no-refs runs
  96–103 min) under 14–21 GB swap; the 26 s/img estimate assumed less memory pressure.
- **Determinism:** fresh seeds 7/42 vs the 2026-12-14 (A5) and 2026-12-20 (A6) images: 128/128 byte-identical
  (`notes/figures/paper-determinism/`).
- **Results** (`notes/figures/paper-seeds.md`; DINOv2 margins, my scorer, not human labels; exploratory, ~70
  comparisons, effect sizes and seed agreement rather than p-values). Codex recomputed the key numbers independently:
  PASS WITH NITS (`notes/codex-review-paper-seeds-results.md`; nits applied: wins/losses/ties shown, exploratory note).
  - Prompt format, no LoRA, refs: short vs long prompt lifts two-shot placement 52/70 → 70/70 and brings tone much
    closer to the style refs (0.809 → 0.501), both on 7/7 seeds.
  - LoRA vs refs-only at the same short prompt: A5's clearest gain is Dragon singles (+0.074, 7/7); duo Dragon +0.024
    (6/7); Panda shifts slightly down (−0.005 singles, −0.008 duos; intervals span zero). The refs already carry Panda.
  - A5 vs A4 is a trade-off, not a win: A5 higher on singles (+0.020 refs 5/7; +0.035 no refs 7/7); A4 higher on
    two-shot identity for both characters in both settings, Dragon on 7/7 seeds (refs −0.034). Both place 70/70.
    The 2-seed claim "A5 best identity" holds for singles only.
  - A6 is lower than both A5 and A4 on two-shot Dragon identity on 7/7 seeds (vs A5: −0.050 refs, −0.086 no refs),
    and places 65/70 (refs) / 66/70 (no refs) vs 70/70. The 2-seed A6 conclusion stands, now with seed agreement.
- **Reading for production:** A5 stays the default for single-character panels; two-shots use FLUX 3 + bboxes anyway.
  If a 4B two-shot is ever needed, A4 scored better there. No default changed (Anuj's call).

## 2026-12-23 (evening) — venue, claims audit, eval release update
Anuj: arXiv's endorsement requirement is a blocker, so the report goes to SSRN, as his previous paper did; he asked me to check the format and to verify the claims.
His answers ("yes / yes / yes (same as the prev paper)") covered three things:
- a separate private repo for the paper;
- fixing the Hugging Face card and uploading the sweep;
- the same author block and declarations as before.

- **Venue:** SSRN takes one PDF with no template, so the existing LaTeX layout works. Material use of generative AI must be disclosed in the PDF and with the abstract.
- **Claims audit:**
  - Codex needed four rounds to clear it (FAIL, FAIL, FAIL, then PASS WITH NITS).
  - Corrected, with their conditions:
    - training memory: system memory plus swap, not training memory;
    - generation time: medians per arm;
    - cost: $3.97 for images plus $0.15 for the audit, $4.12 in all;
    - the layered-move headline: 7/9 at first, 9/9 after one fix, blend 0/9 instructions;
    - the gate numbers: judge plus DINO guards.
  - Every image rating in this repo is Claude's (`labeller: claude-visual`), including the files named `*-human.jsonl`. Human records are the author's dataset approvals, sign-offs and sheet-level remarks.
- **dpvd-eval on Hugging Face** (Codex PASS WITH NITS before upload, `notes/codex-review-hf-eval-sweep.md`):
  - The card tag `human-labels` is now `ai-labels`.
  - Added the 8 sweep runs: images, sidecars, scores and summaries, but no configs or stdout.
  - Also added the queue log, the analysis and the determinism checks.
  - `stage_hf_eval.py` now cleans `.log` files too, and refuses any home path in any file that is not a PNG. The first staging still had local paths in the queue log; the scan caught them before upload.
  - 3,405 files are on the Hub, with sha256 checked against the LFS records. The dataset is public, and the new files load without a login.

## 2026-12-23 (night): blind-label tool, report figures, first full draft

- **Blind labels for Anuj** (`scripts/blind_label_server.py`, http://127.0.0.1:8767/): 8 (scenario, seed) cells (2 Panda, 2 Dragon, 4 two-shots; RNG seed 20261223) x the 8 sweep arms = 64 images under blind ids. Overall usable / fix / reject plus canon checks. Labels go to `notes/figures/paper-blind-anuj.jsonl` (labeller "anuj"). The key stays in `runs/paper-blind/` (not in git). `scripts/blind_label_score.py` unblinds and tallies afterwards. No labels yet.
- **Figures** (`scripts/paper_figures.py`): `paper-fig-deltas.{pdf,png}` plots paired mean identity differences with seed-bootstrap CIs on a shared x-scale (palette validated). `paper-fig-arms.png` is 4 scenarios x 5 arms at seed 1, fixed before viewing. At that seed, no-LoRA short and A4 draw Dragon wings, the long prompt puts the Dragon in a hoodie, and A6's two-shot Dragon has Panda ears, patches and spectacles (claude-visual).
- **Draft** in the private paper repo. All 16 arXiv citations checked against their abs pages; model and software entries checked via the HF and GitHub APIs. Codex reviews: r1 FAIL (10 changes), r2 FAIL (6), r3 FAIL (3), r4: every manuscript change confirmed. The only open item is that the FLUX 3 bbox peaks (findings.md, this commit) must be public, which needs a push.

## 2026-12-24: blind labels, Claude first, then reviewed by Anuj

- Anuj: "i suggest you label, i review and audit and finalize". Claude labelled all 64 blind items first (`notes/figures/paper-blind-claude.jsonl`, `claude-visual`, written before unblinding): 8 usable, 32 fix, 24 reject. Claude had already seen the seed-1 grid (`paper-fig-arms.png`), which shows wings in A4 and no-LoRA short. The blind cells use other scenes and seeds, but that prior could have shaded Claude's calls.
- `blind_label_server.py` review mode: Claude's label is pre-filled and marked as Claude's until Anuj acts (A accepts; U/F/X or a check changes it). Each saved row carries `reviewed_from: "claude-visual"` and `agrees_with_claude`. Fixed a page-script break: an apostrophe in "Claude's" ended a JS string.
- **Anuj's final labels** (`paper-blind-anuj.jsonl`, `paper-blind-results.md`): 9 usable, 31 fix, 24 reject.
  - b01–b10 were labelled independently on 2026-12-23, before Claude's labels existed. Overall agreement with Claude: 4/10; overall and checks both identical: 1/10. Claude is stricter on wings and Panda ears (Claude reject, Anuj fix) and on incidental text (Claude fix, Anuj usable).
  - b11–b64 were reviewed starting from Claude's labels: Anuj kept 49/54 overall verdicts, changed 5 (3 fix→reject, 2 usable→fix), and every kept item also kept Claude's checks. These 54 are author-reviewed AI labels, not independent human labels.
  - b09 and b10 first had every check unticked (the page defaults to unticked); Anuj filled their checks in on 2026-12-24. The overall verdicts did not change.
- Per arm (usable/fix/reject, author): A5 refs 2/6/0, nolora-long 2/5/1, A6 refs 1/5/2, nolora-short 0/6/2, A5 norefs 1/4/3, A6 norefs 2/2/4, A4 refs 0/3/5, A4 norefs 1/0/7. No wings: A4 norefs 0/6, A4 refs 1/6, nolora-short 3/6, all others 5/6 or 6/6.
- **Paper update and label-tool hardening** (Codex rounds r5-r14 in the private paper repo; r14 PASS WITH NITS, its one nit fixed):
  - Provenance is now decided by the author's first row with a verdict. Independent: that row predates Claude's labels (b01-b10). Reviewed: it was made with Claude's label on screen (the page sends `suggestion_shown`). Otherwise: "no review record". The server stamps rows this way and the scorer reports a provenance section. b09 and b10 have independent verdicts, but their checks were completed after Claude's labels existed.
  - b08 (no LoRA, long prompt, Panda single) had every check unticked in its final row, labelled 2026-12-23 with verdict fix and note "Panda looks short". The scorer treats a final row with every check unticked as "checks not recorded" and leaves it out of the check tallies. Anuj then filled in b08's checks on 2026-12-24 (verdict still fix, note "Panda is short"), so no row is excluded now.
  - Page fixes: an ordered save queue; on any failed save, saving stops and the page asks for a reload (no client-side merging); no input until the data has loaded; drafts kept until a verdict is acknowledged; the header counts acknowledged verdicts only; modifier shortcuts (Cmd+F and the like) are ignored; notes are capped at 500 characters; a warning before leaving with unsaved edits. Tested in the browser against a scratch server and labels file, never the real one.
  - The author's label history shows no damage: the longest note is 87 characters, and the only verdict changes are b03 (none to fix), b04 (fix to reject to fix within 3 s, 2026-12-23) and b55 (usable to fix, with a note).

## 2026-12-24 (late): 007 A/B remark

- Anuj reviewed `runs/007-blind/blind-ab.png` (published original vs the local redo, sides randomised 2026-12-18) and wrote: "looks fine, the background options are more natural (in terms of angle and placement) in the gpt genrated images". He named the GPT side, so this is a non-blind overall remark, not per-panel picks. The key (`blind-key.json`) was not opened. The paper reports it that way (Production use).

## 2026-12-24 (late): licences and the FLUX 3 terms

- The FLUX Kommunity License of FLUX 3 Image Klein (pinned at commit 3b767ff9) section 4(b) prohibits using the model, its derivatives, or their outputs to improve another AI model with a similar function, including for non-commercial training. Every dpvd adapter (A0-A6) fine-tunes FLUX.2 klein 4B on FLUX 3-processed images (the 40 text-removed comic crops in all runs; 61 of 270 images in A6). Codex also notes that section 1(a)(iii) could classify the adapters as FLUX 3 derivatives, which would bring the section 3 notice duties; this is left open.
- Options given: (a) keep the LoRA public and disclose, (b) ask BFL, (c) retrain without FLUX 3 images. Anuj: "a".
- Cards drafted (scripts/publish_hf.py, scripts/stage_hf_eval.py) with CC BY-NC 4.0 as a **proposal pending Anuj's approval** for his licensable contributions; configs and scripts Apache-2.0; per-source provider terms; the character sentence; the FLUX 3 disclosure. Codex licences r1 FAIL, r2 FAIL, r3 PASS WITH NITS (nit applied). Nothing uploaded.
- Anuj: "the paper can also be on HF i think". HF Papers only lists arXiv papers; the options are to add the PDF to a repo, or link the SSRN page from the cards once it is live.

## 2026-12-25: licence confirmed, report PDF on HF, release

- Anuj, on the licence: "CC BY-NC 4.0"; on the paper on HF: "1" (attach the PDF to a repo and link it from the cards); on the paper's TODOs: "complete teh todos"; on the Gmail address in the author block: "keep it (refer the prevoius paper)"; on push and the HF card updates: "OK".
- Cards: `license: cc-by-nc-4.0` on dpvd-lora, dpvd-dataset and dpvd-eval; "proposed / pending" removed. The report PDF is staged in dpvd-eval as `paper/dpvd-local-comic-art.pdf` (`stage_hf_eval.py --paper`; the PDF is built in the private paper repo and never committed here); the LoRA and dataset cards link to it. `publish_hf.py --card-only` replaces only README.md.
- The Role Contrast paper has no competing-interests or AI-responsibility statement to copy, so Claude drafted both (author to check before the SSRN upload).
- Codex release review r1 FAIL: the drafted declarations needed the author's confirmation; `--card-only` still read local training files; the eval card listed the PDF even when not staged; the PDF needed a type check and a scan inside compressed streams. Code fixed. Anuj chose, from options Claude offered: competing interests "No competing interests" (text: "The author declares no competing interests."); AI-use "Directed + responsible" (text: "The author directed the work, reviewed the blind labels and takes full responsibility for the content of this report.").
- Codex release r2 FAIL (PDF validation), r3 FAIL (CR-delimited streams, comment-only file), r4 PASS WITH NITS (nit applied: the PDF is exempt from text path cleanup, so its bytes are scanned unchanged).
- Released 2026-12-25: comic-workflow pushed (84c530b..d1abaa1), paper repo pushed; dpvd-eval uploaded with the report PDF (3477 files, PDF sha256 matches, public URL 200, card licence cc-by-nc-4.0); dpvd-lora and dpvd-dataset cards replaced (licence set, no 'Proposed', report link present). Repo visibility unchanged (all public).

## 2026-12-25: FLUX 3 terms after release; repos made private; licence gate

- Anuj asked for a direct answer on whether the LoRAs are FLUX 3 Derivatives. Claude's reading (not legal advice): yes under section 1(a)(iii) (a model trained on FLUX 3 synthetic Output that behaves similarly), and the training itself is prohibited by section 4(b) with no non-commercial exception; disclosure does not cure it. Claude had checked only the non-commercial condition when FLUX 3 entered the pipeline and never read 4(b).
- Anuj: "yes, do the 15-minute fix and the licence gate". While building the gate, the other sources turned out restricted too: Tencent's Hunyuan licences for its open-weight models forbid using outputs to improve any AI model other than Hunyuan and its derivatives (the API preview's own terms were not found); Gemini API and OpenAI terms restrict developing competing models; BFL API and Seedream terms were not confirmed. The original plan had noted provider "don't build competing models" terms and said to keep the dataset private; that note was not carried into the public release.
- dpvd-lora made private (Anuj approved the fix). Asked about the dataset, Anuj chose "Make it private (Recommended)"; dpvd-dataset made private. Both verified: anonymous requests get 401. dpvd-eval stays public with a "not for training" note.
- Licence gate: `data/source-terms.yaml` (per source model: terms URL, date checked, clause, train allowed / unclear / blocked; no entry = blocked) and `scripts/licence_gate.py`. `build_data_A5.py` refuses to build, `publish_hf.py` refuses a full LoRA or dataset upload, and `intake_cells.py` refuses an unregistered model. All 270 A6 images are blocked. Tests: `tests/test_licence_gate.py`.
- Paper: abstract, limitations, lessons and data availability revised (LoRAs and training images not distributed); PDF rebuilt and re-uploaded to dpvd-eval after Codex gate r6 (sha256 matches; public URL 200); the private dpvd-lora and dpvd-dataset cards now carry a withheld note. Anuj asked whether the PDF needed a revisit before SSRN (Claude: yes) and said "once done, udpate the pdf".
- Codex gate r1 FAIL: an allowed model masked an unregistered edit; upstream followed one hop only; an empty source list passed; the build checked caption sources but copied pixels by `image`; the publisher checked only A6 while uploading every adapter; two hooks ran after writes; the Hunyuan quote dropped its exception. All fixed: every recorded model field is checked, upstreams are followed to the end, empty or unknown lineage is refused, the build verifies each copied image's sha256 against its recorded source, every adapter needs its own provenance manifest (only A6 has one), and the publisher and intake preflight before writing. Hunyuan is now `unclear` (still blocked).
- FLUX licence section 8(a): any breach terminates the licence automatically; 8(d): then stop all use, access and Distribution of the FLUX Model and Derivatives. On a literal reading this covers local use of FLUX 3 Image Klein and of the dpvd LoRAs (if they are Derivatives). Outputs are not Derivatives, so 8(d) does not name the eval images; they stay public, non-commercial, with a not-for-training note. Reported to Anuj; reinstatement or permission can only come from BFL.
- Codex gate r2-r5 FAIL (publisher bound to exact files and hashes, staged copies, provenance-row models checked, crop lineage, duplicate keys, training preflight in run.py and every A0-A6 queue, non-PNG images, one --config), r6 PASS WITH NITS (nit applied: --con abbreviations and a trailing bare --config refused).

## 2026-12-25: pipeline switched to the Apache-2.0 model

- Anuj: "switch it to Apache-2.0 model". Production now uses FLUX.2 klein 4B q8 (distilled, 4 steps), no LoRA, 2 reference crops per character and the long canon prompt for both single and two-shot panels (`make_panel.py`; the regenerate action in `iterate.py`; layered plates via `layers_phase1.py plates4b`, called by `make_layered.py`). Bounding boxes are ignored (FLUX 3 only). `casts/dpvd/cast.yaml` lora: null.
- Why the long prompt: in the author's blind labels the no-LoRA long-prompt arm had 2 usable / 5 fix / 1 reject and no wings on 6/6 Dragons; the no-LoRA short prompt had 0 / 6 / 2 and wings on 3 of 6. The automated sweep's placement proxy favoured the short prompt (70/70 vs 52/70); the blind side-placement check went the other way (2/4 vs 3/4). Small samples (8 images per arm).
- Guards: `gen_batch.load()` refuses `flux3` and any LoRA that fails the licence gate (all dpvd LoRAs); `cleanup_crops.py` (FLUX 3 text removal) exits.
- Smoke test `runs/20261225-113806-apache-switch-smoke` (007 p2 single + p3 two-shot, seeds 1-3): 6 images, 15-28 s each, MLX peak 12.25 GB, wall 141.5 s. Claude's look (claude-visual, not a label): Dragons wingless and unclothed, Panda with spectacles and hoodie in all three two-shots.
- tests/test_cast.py: the LoRA equivalence checks now assert the retirement (None, was A5); with a LoRA configured, single prompts are unchanged and two-shot prompts drop the boxes (the 4B model takes none); without one, every prompt is the long canon prompt.
- Codex apache r1 FAIL: `preview_guidance_probe.py` loaded a LoRA directly (now gated); `production/007-finish.sh` passed A5 to outpaint (removed); a configured-LoRA two-shot could still carry boxes (removed); placement attribution corrected.
- Codex apache r2 PASS WITH NITS (nit applied: layers_phase1 usage marks the flux3 command retired).

## 2026-12-25: blind check of the Apache-only production (prod-blind)

- Anuj said "yes" to a 4B-only quality check. The new production setup equals the paper sweep's no-LoRA long-prompt arm (same model, steps, refs, prompt, seeds), so no images were generated. `scripts/build_prod_blind.py` pairs it with the old production on the same cells: singles e01-e06 at seeds 3 and 4 (old: A5 LoRA, short prompt), two-shots e07-e16 at seeds 7 and 42 (old: FLUX 3 with boxes, 16 steps). 32 cells x 2 arms = 64 images under ids p01-p64 (RNG seed 20261225); key in `runs/prod-blind/` (not in git).
- `blind_label_server.py` and `blind_label_score.py` take `--set` (paper-blind outputs unchanged, checked byte for byte). Page: http://127.0.0.1:8769/ (`--set prod-blind --port 8769`).
- Claude labelled all 64 blind first (`notes/figures/prod-blind-claude.jsonl`, claude-visual), the same review workflow as the paper round. Results stay out of the journal until Anuj has reviewed, so they cannot steer his labels. One image (e07 s7, new arm) is byte-identical to a paper-round image.
- Codex prodblind r1 FAIL (the page served only bNN image names; fixed), r2 PASS.

### prod-blind results (after Anuj labelled all 64; he said "labelled all")

Scored with `blind_label_score.py --set prod-blind` -> `notes/figures/prod-blind-results.md` (author) and `prod-blind-claude-results.md` (claude-visual). Author's final verdicts; every one of the 64 was reviewed starting from Claude's blind label (none independent). He changed 6 verdicts (p16 usable->reject, p17 fix->reject, p21 fix->reject, p43, p55, p59 usable->fix) and the check ticks on 2 rows (p16, p17); the canon-check table is therefore mostly Claude's ticks (e.g. "Dragon has 4 hands" on p21 and p36 is in his note, not in the anatomy tick).

| arm | panels | usable | fix | reject |
|---|---|---|---|---|
| old (A5 LoRA singles, FLUX 3 + boxes two-shots) | singles 12 | 6 | 4 | 2 |
| new (FLUX.2 klein 4B, no LoRA, long prompt) | singles 12 | 3 | 8 | 1 |
| old | two-shots 20 | 14 | 6 | 0 |
| new | two-shots 20 | 7 | 6 | 7 |

- Paired by cell (usable > fix > reject), new vs old: singles 3 better / 4 worse / 5 equal (no clear difference); two-shots 3 / 12 / 5 (exact two-sided sign test on the 15 untied pairs p = 0.035); all 32 cells 6 / 16 / 10 (p = 0.052). Small sample, one rater reviewing AI suggestions.
- The cost of the Apache-only switch is in two-shots: 7 of 20 new two-shots rejected, none of the old. Failure modes: character blending (both characters panda-dragon hybrids: e11 at both seeds), Dragon wearing a hoodie (e08 at both seeds, e14 s42), Panda with a dragon tail (e08), Dragon with four hands (e13 s7; also noted on e13 s42, rated fix, anatomy box left ticked on both), a wing-like fin (e12 s42). Five of the seven rejects are dragon-left scenarios (e08, e11, e14). The old two-shot arm used FLUX 3 bounding boxes, which the new setup cannot use.
- Singles: fewer usable as is (3 vs 6) but more fixable, and both old single rejects (e01 tea pouring, seeds 3 and 4) were not rejects in the new arm; the new arm's one single reject is e06 s4 (p17, 'looks like baby panda').
- Claude's blind labels alone gave the same direction (two-shots: new 8/6/6, old 14/6/0).
- Codex prodblind-results: PASS WITH NITS (failure-mode attribution, singles sentence); both applied.

## 2026-12-27: layered two-shots on the Apache-only stack (layered-blind)

- Anuj: "do the next steps" (after the proposal to test the layered route on the failing two-shots). Plan and spec pre-registered and pushed before any run (`notes/plan-layered-apache-duo.md`, `production/layered-apache-duo.yaml`, 8f0b8bc); Codex plan review r1-r4 FAIL, r5 PASS. Main change from the review: new opt-in `anchor: bbox` places each character layer inside its scenario box instead of at the flat target's judged heads (the failed flats have wrong layouts, e.g. e08 sides swapped); also per-layer box/align for contact, clean bg crops, tone on the bg crop only, strict plate_require counts, non-gating diagnostics.
- Run `scripts/queue_layered_apache.sh`, 07:31-08:26 (55 min, sequential, one model at a time): all 20 regenerated targets/controls byte-identical to the prod-blind flat images; all 10 panels "layered"; every manifest recomposes exactly. Every plate passed plate_require (Codex checked the images: the required objects are visible). 9/10 chosen plates carry tone_guard "fail" (diagnostic only).
- Not independent: e08 s7/s42 and e11 s7/s42 picked byte-identical character layers (the layers come from the pose text and layer seeds 1-4, not the target seed), so the 7 rescue cells are 5 scenarios' worth of layer draws.
- Blind set `runs/layered-blind/` (builder `scripts/build_layered_blind.py`, RNG 20261227): 10 cells x (flat, layered) = 20 items l01-l20; page `blind_label_server.py --set layered-blind --port 8770`. Claude labelled all 20 blind first (`notes/figures/layered-blind-claude.jsonl`). The arm is visually guessable (both raters saw the flats in prod-blind; image file size is a weak cue too): disclosed.
- Codex review of run and round: PASS WITH NITS. Nits recorded: anchor containment is within 3 px (resampling edges), not literal; `plate_dup_props` lists required props as duplicates (label only, selection used the right rule); Claude's l01 label ticks "matches the scenario" while its own note says side by side, not back to back (left as recorded, flagged to Anuj).
- Results stay out of the journal until Anuj has reviewed.
- Results (after Anuj: "done"; labels reviewed from Claude's, none independent; 19/20 verdicts kept, l01 usable -> fix). Readout `notes/figures/layered-blind-readout.md`, tally `layered-blind-results.md`. Flat 2 usable / 1 fix / 7 reject; layered 4 / 6 / 0. Rescue cells: 7/7 rescued by the plan's note-based rule (5/7 if every check the flat failed must pass: both e08 layered images still fail "matches the scenario", hand short of the shoulder); 5 distinct layer pairs (5/5, strict 4/5); layered verdicts 4 usable, 3 fix. Every noted defect (hoodie, tail, hybrids, wing fin, extra hands, bubble, logo) gone. Controls: layered worse on 2/3 (e07, e09; e16 equal at fix against this round's flat, worse against its prod-blind usable). All layered failures are staging (desk alignment, Panda on the desk, contact, distance, scale); "matches the scenario" flat 8/10, layered 4/10. Descriptive for cells chosen by prior rejection; arm guessable; one rater.
- Codex results check: r1 FAIL (the readout's own stricter defect rule contradicted 7/7; control defect column; notes; wording), fixed; r2 PASS WITH NITS, applied (notes/codex-layered-results*.md in the paper repo).
- Reading: layering fixes character identity on the failing two-shots but costs staging; the route is not a drop-in replacement for the flats that already work. Next step if wanted (not approved): fix staging (shared desk/plate geometry, contact, scale) and route only rejected flats through layering.

## 2026-12-27: "do all of these" (staging fix, SSRN, Context, BFL letter, disk)

Anuj: "do all of these", on five pending items. What was done, item by item:
- **Disk:** the 18 `runs/hf-eval-staging-*` folders (~10 GB) went to the Trash (`trash`, recoverable), not deleted.
- **SSRN:** Anuj uploads it himself. The pack is in the paper repo (`notes/ssrn-upload-pack.md`): title, plain-text abstract (203 words), keywords, date, AI disclosure, CC BY-NC 4.0. Codex PASS WITH NITS.
- **BFL letter:** brackets filled from records (paper repo `notes/bfl-request-draft.md`, revision 2), with a recipient from BFL's API terms (legal contact, section 9(d)). The licence commit is byte-identical to the cached snapshot, and the report URL's sha matches the build. Codex r1 FAIL, r2 PASS WITH NITS. **Not sent:** sending needs Anuj's yes on the exact text and recipient.
- **Context:** regenerated, not published as is (the r2 art used FLUX 3 and A5). Spec `production/context-r4.yaml` (context-r2 plus `anchor: bbox`, Panda boxes shrunk 0.85 to follow "the dragon should be a little bigger than the panda"). Run `runs/layers/episodes/2026-12-27-context-r4`: exit 0, all 4 panels layered, every seed passed except p4 panda (3/4). Claude's visual read (claude-visual): on-model, Dragon taller, no logos. The pick sheets wait for Anuj's sign-off.
- **Staging fix:** plan `notes/plan-layered-staging.md` (Codex plan review r1-r4 FAIL, r5 PASS WITH NITS). Pre-registered before the run, with a pinned sha256 baseline of every v1 input (`notes/figures/layered-staging-baseline.json`). New compose rules (prop layers such as a desk, `height_ratio`, `contact`, strict object ownership, frozen-input reuse, and a replay judge for byte checks) in `scripts/staging.py`, `layers_phase1.py` and `make_layered.py`. The Codex code review took nine rounds (r1-r8 FAIL, r9 PASS): plate ownership list, seed retry on a forbidden object, the shared e08 Dragon, prop visibility measured on the composed raster, zero-alpha guards, and binding resumes to the pick (spec, scene, layer and plate hashes). Legacy composites are byte-identical under replay (2 fixtures, 4 images). Commits a3bc20c (code) and 13cd4ad (blind round: builder, per-item staging checks, readout; Codex r1 FAIL, r2 PASS WITH NITS).
- Staging run `runs/layered-staging` (Trackio `dpvd-layers/layered-staging`) started after the code commit. Results stay out of the journal until the blind round is labelled and reviewed.
- Staging run done: 12:51-13:03 (12 min), exit 0, all 6 panels "layered". Every reused input matches the pinned baseline. e08-s42's Dragon is byte-identical to e08-s7's pick, and every composite recomposes exactly (max diff 0). Diagnostics: the e07 desk top is within 1 px of the laptop's lower edge over all 291 columns (T1). The e09 desk is placed as planned (top 0.62 ≤ 0.70, left 0.45 ≤ 0.50) and its plate has no desk or monitor. e12's plate counts desk/table/chair/laptop 0 and floor 1. e16 height ratio 0.85 → 1.00 (Panda shrunk), contact gap 58 → −8 px. e08 contact was already past the target (−9 px), so nothing moved. Gap: e12 has only plate rules, so its manifest has no `staging` / `plate_forbid_bad` entry; the plate counts are in `plate_props`.
- Blind set `runs/staging-blind/` (12 items s01-s12, RNG 20261228, no cell missing). Claude labelled all 12 blind first (`notes/figures/staging-blind-claude.jsonl`, claude-visual). Page: `blind_label_server.py --set staging-blind --port 8771`. Results stay out of the journal until Anuj has reviewed.
- Results (after Anuj: "I have reviewed"; all 12 labels reviewed starting from Claude's, none independent; 9 verdicts kept, 3 changed, no tick changed: s02 e09-v1 fix→reject "foating", s05 e12-v2 usable→reject "Dragon is big, missing its tail; the body is not proportionate", s08 e16-v2 usable→fix "Dragon is small"). Readout `notes/figures/staging-readout.md`. **Better 2 (e07, e09), worse 1 (e12), equal 3 (e16, e08 x2): the pre-registered criterion (≥4 better, 0 worse) is not met.** Claude's own labels gave 3 / 0 / 3, also not met. Staging ticks v1 1/10 → v2 8/10; "matches the scenario" 0/6 → 3/6. e12's two arms have byte-identical placed character layers (only the plate changed), so the Dragon named in the s05 note is in v1 too. Ticks left as recorded against the notes: s05 keeps the anatomy/proportion ticks; s08 keeps "Dragon about Panda's size or larger".
- Decision per plan S8: `props`, `height_ratio` and `contact` stay experimental; no production spec uses them. docs/GUIDE.md now records the two-shot routing: flat first; a rejected flat is eligible for a manually reviewed layered retry with its own sign-off; a failed retry leaves the flat rejected; no judge-based routing; the rescue and control numbers. New `scripts/layered_spec_stub.py` writes the retry spec stub (TODO for anything unknown; preflight now refuses TODO), with `tests/test_spec_stub.py`.
- Open: e08's hand-on-shoulder (contact only slides layers sideways; a vertical rule or a different pose is needed); the e09 monitor faced away from Dragon.
- Codex results check: r1 FAIL (GUIDE routing missing, an unsupported desk/tail remark, "blind" → "withheld" wording), r2 FAIL (stale lettering item, stub crash on a bbox without coordinates), r3-r4 FAIL (external paths recorded resolved), r5 PASS (paper repo notes/codex-staging-results*.md).

## 2026-12-27: Context r4 sign-off, export, art plan and artwork review

- Anuj: "approave." Asked for its scope, he chose "All 4 Context r4 sheets". This is recorded verbatim in the episode's `art/user-signoff.json`, with the pick-sheet sha256s. The r3 entry there is now marked as revision r3.
- BFL letter: Anuj asked why it was still pending when the project had moved to Apache. I explained that the switch covers use from 2026-12-25 on, but not the earlier adapters trained on FLUX 3 outputs (public 2026-12-22 to 2026-12-25), nor dpvd-eval's public FLUX 3 images; I also said the letter is optional. He chose "Don't send it". The letter is not sent and the draft stays in the paper repo as a record.
- r3 archived in the episode: `revisions/r3-flux3-a5-72px/` (art, plan, spec, episode, artwork and composition receipts); receipts in `reviews/archive/r3/`. Export `export_episode.py production/context-r4.yaml <episode> --no-generate --out runs/layers/episodes/2026-12-27-context-r4`: preflight ok. Each panel's only needs_review item is the mandatory pick sheet. Balloon overlap 0, and every model in provenance is FLUX.2 klein 4B q8 with no LoRA. recompose_max_diff 0.
- Art plan updated to r4 (spec = `production/context-r4.yaml`, Panda boxes, placement from the bboxes). It discloses that r4 had no pre-pick labels (one-pass run), so the r4 automatic pick is not measured against labels. Codex Visual editor: r1 fail (clearance text still said placement came from the target), r2 pass; receipt written, `pipeline.py check --through art_plan` passes.
- Codex Visual reviewer, artwork: **fail** (`notes/codex-review-context-r4-artwork.json`). Images, provenance, identity, continuity and clearance pass. Acting fails: p1 Dragon not visibly sipping, no steam; p2 Panda's upward eyeline weak; p3's smug-versus-skeptical exchange weak. Text fails: a faint oval emblem on the p2 laptop lid (Claude checked a crop: confirmed). Waiting for Anuj's decision; the artwork receipt stays pending.
- Anuj on the artwork findings: "Retouch the lid (Recommended)" for the p2 mark and "Accept as is" for the acting (both recorded in `art/user-signoff.json`). Retouch: a new Panda layer `p2/green/mattes/p2-panda-green__s1__layer__retouch-lid.png`. A feathered ellipse at layer px (713, 561), radii 24×26, is filled with the lid texture from 60 px above, level-matched; alpha is unchanged and no generator was used. The candidate `p2/retouch-lid/retouch-lid__layers.json` has the original manifest as its parent and its own `loop.jsonl` record (lora null). Its composite differs from the signed p2 in 675 px, all within x 333-363, y 809-842. Re-exported with `--use p2=...`: p1, p3 and p4 are byte-unchanged; p2 recomposes exactly and its provenance lists the retouch edit (lora null). The before/after sheet `p2/retouch-lid/signoff-sheet.png` waits for Anuj's sign-off.
- Anuj: "Sign off retouched p2" (recorded with the sheet's and art/p2.png's sha256). Codex Visual reviewer artwork r2: **pass 5/5** (`notes/codex-review-context-r4-artwork-r2.json`). Acting is recorded as accepted by Anuj: Codex says this is consistent with the contract, and the findings stay documented. The p2 emblem is gone and only lid pixels changed.
- Real render `renders/c31c90d44d156877` (the renderer calls `python` from PATH; system python3 has no Pillow, so it ran with `~/.venvs/comic-workflow/bin` first on PATH; nothing installed). Codex Layout reviewer composition: **pass 5/5** (`notes/codex-review-context-r4-composition.json`): 4 panels, Z order, exact footer, tails to the speakers, all 9 lines legible at 390 px (72px exception). `pipeline.py check --through composition` passes. Package/publishing untouched (Anuj's call).

## 2026-12-27: report submitted to SSRN

- Claude filled the SSRN form in Chrome (steps 1-5). Anuj uploaded the PDF himself (auto mode blocked the browser upload), ticked the terms, chose the licence and submitted ("done"). Abstract ID 7871398, status PRELIMINARY_UPLOAD. The PDF is the 25 December build, identical to the copy in dpvd-eval; the later prod-blind, layered-blind and staging results can go in an SSRN revision.
