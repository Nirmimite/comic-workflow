# Findings: local comic generation for Dev Panda & Vibe Dragon (as of 2026-12-17; later additions dated inline)

Results per stage, distilled from `notes/journal.md` (the dated record, including failures) and `notes/figures/`.
Numbers are copied from there; each section names its source. Machine: M5 Pro, 24 GB; mflux 0.24, mlx 0.32.
Labels marked "mine" are claude-visual labels, not Anuj's. Anuj's own calls are quoted where they exist.

## Headline
1. **Generation runs locally on 24 GB.** FLUX.2 klein 4B q8 + our A5 LoRA makes single-character panels in ~15–28 s;
   FLUX 3 Klein q8 + refs + bboxes makes two-shots in ~85 s. LoRA training (512², rank 16) fits: peak ~17–19 GB.
2. **Prompt format and data mattered more than model size.** Short caption-style prompts lifted two-shot placement
   0.70 → 0.95–1.00. A5 (recaptioned + class nouns) scored the best LoRA identity, but see the 2026-12-19 correction
   below: its caption provenance was partly wrong, so the credit to recaptioning is not established.
3. **Editing with the 4B model is the weak link.** Moves, removals and whole-panel edits break backgrounds; the local
   judge passes many of those. **Layered panels** (plate + RGBA character layers) fix moves and removals exactly.
4. **The local judge (Qwen3-VL-8B) is useful but not trustworthy alone**: it cannot score removals, no-op edits,
   seams or "surprised"; those stay human-reviewed.

## Stage 1: baselines without training (journal 2026-12-12)
| Model | single-char identity margin | two-shot placement | s/img | peak |
|---|---|---|---|---|
| FLUX.2 klein 4B q8, refs | 0.309 | 6/8 | 36* | 12.4 GB |
| FLUX 3 Klein q8, refs | 0.293 | 8/8 | 96 | 11.2 GB |
| FLUX 3 Klein q8, refs + bboxes | — | 8/8 (Dragon margin 0.449) | ~95 | — |
| Qwen-Image-2.1 q4 | 0.353 | 8/8 | 251 | 22.6 GB |
| FLUX.2 klein 9B q6 | 3/20 images before out-of-memory | — | 117–178 | 23.1 GB |
\*measured under 13 GB swap. Qwen: right identity, wrong rendering density (tone 0.735), too heavy. 9B dropped (Anuj).
- References carry identity but anchor the viewpoint to their own 3/4 views (rear, profile, strong expressions fail).

FLUX 3 q8 refs + bbox, 3-seed duo run `20261213-100027-flux3-q8-refs-bbox-duo10-3seeds` (30 images): median 84.7 s/image, MLX peak 11.33 GB, host swap peak 5.93 GB (from its `scores_summary.json` / `summary.json`; recorded 2026-12-23 for the report).

## Stage 2: dataset (journal 2026-12-13)
- Comic crops: 43 (28 from published episodes, 15 from the seamless/apologise drafts); 22 Panda + 13 Dragon + 8
  two-shots; text removed by a FLUX 3 edit (2 edit defects).
- Fill: local FLUX 3 (30), OpenRouter teachers ($4.12 of $5, local ledger `data/incoming/openrouter/ledger.jsonl`, git-ignored).
  Acceptance (bulk approvals, so an upper bound): Hunyuan 158/161, Nano Banana 3 119/119, Seedream 9/9, FLUX 3.1 9/9.
  $/approved cell (batch-02/03): Hunyuan ≈ $0.0066, FLUX 3.1 ≈ $0.0083, Seedream ≈ $0.018, Nano Banana 3 ≈ $0.027.
- VLM audit ($0.14): 65% of training images had ≥1 flag; ~140 view captions did not match the image (the captions
  described the request). Codex batch-04 pack is ready for Anuj ($0), not run.

## Stage 3: LoRA (FLUX.2 klein base 4B, joint LoRA, applied to distilled 4B)
| Run (@1320) | prompt | single margin | placement | Panda | Dragon | tone dist |
|---|---|---|---|---|---|---|
| A1 refs | long | 0.308 | 0.70 | 0.218 | 0.308 | 0.529 |
| A1 refs | short | 0.330 | 1.00 | 0.258 | 0.284 | 0.460 |
| A3 refs | short2 | 0.329 | 1.00 | 0.272 | 0.290 | 0.500 |
| A4 refs | short2 | 0.327 | 1.00 | 0.271 | 0.291 | 0.477 |
| **A5 refs** | short3 | **0.349** | 1.00 | 0.265 | 0.303 | 0.500 |
| **A5 text** | short3 | **0.352** | 1.00 | 0.237 | 0.303 | 0.706 |
| A6 refs | short3 | 0.340 | 1.00 | 0.270 | 0.233 | 0.513 |
| A6 text | short3 | 0.316 | 1.00 | 0.280 | 0.225 | 0.711 |
- A0 (40 real crops) already taught identity + style; LoRA trained on base transfers to distilled 4B.
- Teacher data taught rear views and canon (A2/A3); prompt format mattered more than the data change (A1/A2 short).
- A5 = recaptioned to what is drawn + class nouns ("wingless dragon"): best identity.
  **Correction 2026-12-19:** 123/365 A4/A5 caption records point at a same-named Hunyuan cell (true sources: Nano
  Banana 105, FLUX 3.1 9, Seedream 9), so A5's audit-based drops/rewrites for those used the wrong audit. Scores stand;
  the causal credit to recaptioning is not established (journal 2026-12-19). Still failing: pure profile
  (comes out 3/4), text-only Panda loses spectacles, `</>` hoodie logo with refs, wings on "dragon leans over".
- A6 (2026-12-20) = A5's rules on the corrected sources (270 kept, 95 dropped, 49 rewrites): not better than A5. Panda
  about unchanged; Dragon lower in both arms (single margin about -0.03 paired, A6 better on 1-2/6; two-shot Dragon
  margin 0.30 -> 0.23); visually near-identical, and the s42 "leans over" wings are gone. Two seeds cannot say how
  general the Dragon drop is; the cause of A5's gain over A4 stays unresolved. The default stays A5.
- **7-seed sweep (2026-12-23, `notes/figures/paper-seeds.md`; 112 images per arm, all regenerated; seeds 7/42
  reproduced 128/128 byte-identical).** Exploratory (about 70 comparisons); seed agreement in brackets.
  | arm (short3 unless noted) | single | Panda | Dragon | duo Panda | duo Dragon | placement | tone |
  |---|---|---|---|---|---|---|---|
  | A4 refs | 0.333 | 0.315 | 0.376 | 0.267 | 0.330 | 70/70 | 0.489 |
  | A5 refs | 0.339 | 0.311 | 0.400 | 0.263 | 0.306 | 70/70 | 0.519 |
  | A6 refs | 0.331 | 0.307 | 0.385 | 0.258 | 0.263 | 65/70 | 0.533 |
  | A4 no refs | 0.300 | 0.264 | 0.344 | 0.273 | 0.310 | 70/70 | 0.633 |
  | A5 no refs | 0.337 | 0.280 | 0.401 | 0.242 | 0.311 | 70/70 | 0.670 |
  | A6 no refs | 0.302 | 0.279 | 0.373 | 0.256 | 0.237 | 66/70 | 0.712 |
  | no LoRA, refs | 0.326 | 0.318 | 0.333 | 0.268 | 0.302 | 70/70 | 0.501 |
  | no LoRA, refs, long prompt | 0.297 | 0.277 | 0.363 | 0.254 | 0.257 | 52/70 | 0.809 |
  - Short vs long prompt (no LoRA): placement 52/70 → 70/70, tone 0.809 → 0.501 [7/7 each].
  - A5 vs refs-only (same prompt): Dragon singles +0.074 [7/7]; Panda about unchanged (intervals span zero).
  - A5 vs A4: A5 better on singles (+0.035 no refs [7/7]); A4 better on two-shot identity (Dragon, refs −0.034 [0/7
    for A5]). The 2-seed "A5 best identity" holds for singles only.
  - A6: two-shot Dragon lower than A5 and A4 [7/7 each], placement 65–66/70.
- Runs B (separate LoRAs) and C (MOSS, cloud) were not run: FLUX 3 + bboxes solved two-shot placement instead.
- LoRAs A0–A5 + configs: private HF repo `nirmimite/dpvd-lora`.

## Production: 007 "LGTM" redo (journal 2026-12-14)
- `scripts/make_panel.py`: singles → 4B + A5 + 2 refs; two-shots → FLUX 3 + refs + bbox. Outpaint for balloon room;
  tone v3 (gamma, paper protected). Lettered with the compositor's assets via `scripts/letter_page.py` (auto balloon
  placement from judge boxes). Latest: `notes/figures/007-local-lettered-v4.png` (adds the mug labels, sticky note
  and DEPLOY row; placement identical to v3). Every pixel local.
- Open: panel-2 tail long; book spines, poster, p3 books and p4 mug have no matching prop in our art; whiteboard text
  small. Not yet compared blind against the original.

## Local judge (journal 2026-12-14; `notes/figures/judge-bakeoff.md`)
| model | s/img | peak GB | parse | false alarm (published) | catch (cloud-flagged) | L/R locate |
|---|---|---|---|---|---|---|
| Qwen3-VL-4B 4bit | 3.2 | 4.0 | 1.0 | 0.32 | 0.56 | 0.95 |
| **Qwen3-VL-8B 4bit** | 6.0 | 6.4 | 1.0 | **0.16** | 0.52 | 0.95 |
InternVL3.5-1B, Qwen3-VL-2B and MiniCPM-V-4.6 were dropped (flag everything / don't parse).
- Mistake recorded: early calibrations ran on the 4B judge while the loop used 8B; fixed (`judge.LOOP_JUDGE`).

## Edit loop (`scripts/iterate.py`; journal 2026-12-14/15)
| | instructions good (accepted image) | judge precision | judge recall |
|---|---|---|---|
| trial 3 | 18/32 | 0.88 | 0.65 |
| trial 4 (tuned) | 28/32, held-out 10/12 | 0.92 | 0.88 |
| trial 5 | tuned 26/29, held-out-1 13/14, held-out-2 6/9 | 0.91 | 0.90 |
- Fixed: whiteboard-erasing edits (restore outside the edited region), object removal via judge object boxes,
  pose-preserving crop turns, tone match after every edit.
- Open: no-op detection (8B passes 7/10 no-op edits), two-shot moves (held for review), editor can't remove sweat or
  one of two monitors.

## Layered panels (`notes/figures/layers.md`; journal 2026-12-15 → 17)
| op | layers | blend (current loop) |
|---|---|---|
| moves/resizes (P3 + S2) | 9/9, exact | 0/36 |
| remove a character | 4/4, exact | 5/16 |
| expression edits | 12/16 (character-pixel tone) | 13–15/16 |
- Mattes: green chroma key 8/8 (flood-fill and grey key fail). Plates: FLUX 3 only (4B+A5 plates 0/6).
  Plate tone matched on the background only: 4/6 coherent vs 3/6.
- Loop route (`--move-method auto`, opt-in): layout ops → layers, held for review; edits → blend. Chain test P3 5/5.
- `--expr-detail` (feature text in the editor prompt): "surprised" 13/16 vs 7/16 (one blind relabel of all arms);
  smile control 16/16. Default not changed yet (Anuj's call).
- The judge passed 13/24 bad blend moves in S2 (25/36 across P3 + S2) and 0/4 good "surprised" blend edits: judge
  is advisory for these ops.
- Anuj: "looked fine" (P3 Phase 1 sheet), "fine" (expr-detail + chain sheets): sheet-level, not per-tile labels.
- Layered production (`scripts/make_layered.py`, opt-in; journal 2026-12-18): target + 4 green layer seeds +
  automatic pick + FLUX 3 plate + compose; every emitted manifest recomposes exactly. Pick rules v3 on a fresh
  4-panel test (my labels before the pick): 19 good layers accepted, 1 lost, 3 bad accepted (a gesture mismatch),
  1 bad rejected; all 4 panels layered. The pick checks matte, identity, facing (flips all layers when ≥3 seeds have DINO margin < −0.01 and none > +0.01),
  spectacles and logos; pose, gesture and cut-off torsos stay a human check on the pick sheet.

## Process lessons (for the articles)
- Measure what you think you measure: Xet "hangs" were buffered writes (`du` stayed flat); hub `du` undercounts
  shared blobs; mflux loss lives only in checkpoint zips.
- Check the model/config of every offline calibration against the loop's.
- My own labels drift (18/20 test-retest; "surprised" is noisy): relabel all arms together, blind, before comparing.
- Codex reviewed plans, diffs and results throughout (`notes/codex-review-*.md`).
