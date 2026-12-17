# Layered panels (plan: notes/plan-layered-panels.md, Codex reviews: codex-review-layered-panels.md, codex-review-layers-phase1.md)

## Phase 0: character mattes (2026-12-15)
- Characters generated alone with the production single route: FLUX.2 klein 4B q8 + A5 step 1320, 4 steps, refs = P3
  crops (data/refs/p3-*.png). 4 seeds per character per background.
  - Runs: runs/20261215-131325-phase0-gen (paper, grey) and runs/20261215-131943-phase0-green (green key).
- Labels: notes/figures/layers-phase0-labels.jsonl. Rubric per matte: outline / face / ears / shading / border. Fail
  closed on any face or outline leak or bite. Labeller: claude-visual (close-up sheets), not human-audited.

| background | matte | panda usable | dragon usable | failure |
|---|---|---|---|---|
| paper | border flood-fill | 4/4 | 0/4 | background inside the whisker loop kept |
| grey | border flood-fill | 4/4 | 1/4 | same |
| grey | flood-fill + enclosed flat key | 2/4 | 4/4 | holes cut in the grey laptop lid |
| **green (#00ff00)** | **chroma key + despill to grey** | **4/4** | **4/4** | none seen; floor shadows dropped |

- The model keeps the characters monochrome on a green key. The art carries no colour, so greenness alone separates
  key from character, including enclosed pockets.
- Side effects:
  - blue jeans (despilled to grey);
  - an Apple logo on one laptop (s3), which is a content defect, not a matte defect;
  - no ground shadow, which is a harmonize job.
- **Gate (≥3/4 per character): passed with the chroma key.**
- **Deviation:** the planned hand-polygon pixel-loss estimate was not done. Evidence is visual only (full-size and head
  close-ups: runs/20261215-131943-phase0-green/out/mattes/{big,zoom-heads}.png).

## Phase 1: is a layered P3 coherent? (2026-12-15, runs/layers/phase1)
- Inputs:
  - plates: FLUX 3 q8 16 steps, or 4B + A5 4 steps, 2 seeds each, P3 wall crop as reference;
  - layers: the Phase 0 green s1 pair (pre-registered);
  - placement: head boxes from LOOP_JUDGE (P3 heads), with explicit z (panda over dragon).
- Harmonize: one 4B edit restored to (band) the alpha-edge band plus a shadow strip under each figure, or (wide) the
  layer bbox + 0.05. Exact outside the mask: max diff 0 for all 8.
- Controls: the original P3, plus FLUX 3 regenerations at seeds 2 and 3 replayed through P3's own finishing chain
  (outpaint 0.78 → 0.82 → tone).
- Bug caught: v1 matched layer tone on P3's character boxes. Gamma pinned at 1.8 for every layer, so the characters
  came out near-black. v1 is archived in v1-gamma-bug/; v2 has layer tone off.
- Blind sheet runs/layers/phase1/blind-sheet.png (15 images, shuffled, key in blind-key.json). Labels in
  notes/figures/layers-phase1-labels.jsonl. Labeller: claude-visual, labelled by number before opening the key. The
  plate route is recognisable by eye, so the blinding is partial.

| arm | coherent |
|---|---|
| controls (P3 + 2 FLUX 3 regenerations) | 3/3 |
| FLUX 3 plate, no harmonize | **2/2** (mild: characters crisper than the plate, no contact shadow) |
| FLUX 3 plate, band harmonize | 1/2 (one dark graphite aura around the figures) |
| FLUX 3 plate, wide harmonize | 0/2 (aura; a pale rectangle where the edit was restored) |
| 4B + A5 plate (any) | 0/6 (photographic office: the LoRA style doesn't hold with no character in the prompt) |

- **Screen passed** for FLUX 3 plates with no harmonize. Harmonize hurts more than it helps. Anuj's labels of the same
  blind sheet are pending; this is the go/no-go.
- Locked start for Phase 2: plate-flux3__s1__none (blind #13). #10 has a drawn panel border from its plate.

## Phase 2: moves on the same locked start (2026-12-15, runs/layers/phase2, queue scripts/queue_layers_phase2.sh)
- Start: plate-flux3__s1__none (Phase 1 blind #13).
- Instructions (as in move-exp): "move the panda to the left", "move the dragon to the right", "make the panda a little
  smaller".
- Settings: dx ±0.08 / scale 0.85 from candidates(); 1 round, --independent, --restore; judge LOOP_JUDGE (8B).
- `--move-method layers` (iterate.py `Tools.layer_move`) re-places the character's original layer image, scaled about
  the bottom-centre of its judge box, and recomposites. An identity move reproduces the start bit-exactly.
- Blind labels: notes/figures/layers-phase2-labels.jsonl (per-step shuffled sheets
  runs/layers/phase2/blind-step{1,2,3}*.png; claude-visual, labelled by letter before opening blind-key.json).

| arm | candidates good (primary) | 1-vs-1 (seed 101) | judge passed |
|---|---|---|---|
| **layers, no harmonize** | **3/3** | 3/3 | 3/3 |
| blend (current loop) | 0/12 | 0/3 | 12/12 |
| layers + band harmonize | 0/12 | 0/3 | 12/12 |

- Blend failures:
  - a pale washed rectangle where the restore region meets the edit, in 9/12;
  - a vertical whiteboard-frame stub;
  - a second laptop;
  - a whiteboard washed white, with a ghost skyline inside it.
- Band-harmonize failures: a white halo or a dark graphite aura around the moved figure in 12/12. The 4B edit lightens
  near edges, and the restore band makes that visible.
- Layers-none: the plate is complete behind the characters, so the vacated area shows real background (the whiteboard
  frame end appears when the dragon moves right). There is nothing for the editor to invent.
- **The 8B judge passed all 27 candidates.** Its guards don't see halos or washes, so on this panel judge acceptance
  says nothing about move quality.
- Not like for like with move-exp: blend was 4/12 on the original P3 and is 0/12 here. The start differs; this start's
  plate is lighter, which may make washes more visible. Only one panel and 3 instructions: this is a feasibility screen.
- Codex verification (notes/codex-review-layers-results.md): all counts confirmed.
  - The Phase 2 judge model is recorded in each run's stdout.log (`judge=mlx-community/Qwen3-VL-8B-Instruct-4bit` in
    runs/20261215-13{3841,4835,5047}-phase2-*/stdout.log). iterate.py now also writes judge / move_method / layers
    into loop.jsonl's start event.
  - Codex's caveats, accepted:
    - Phase 1 is a provisional screen until Anuj labels the blind sheet.
    - Phase 0 has no pixel-loss estimate.
    - Layers-none has 3 candidates against 12 for each of the other arms.
  - **Next: more evidence before Phase 3** (Anuj's labels; a second scene and more instructions).

## Second scene S2 (2026-12-16; Anuj: "proceed with second scene without my labels")
Plan: notes/plan-layered-panels.md "Second scene" (Codex: notes/codex-review-layers-s2.md, AGREE WITH CHANGES, applied).
All labels claude-visual; Anuj's Phase 1 (P3) labels are still pending.

**Target:** runs/20261216-075006-s2-target (FLUX 3 two-shot, 1152×768, 4 seeds). Dragon LEFT seated with arms crossed,
panda RIGHT standing and pointing, wall screen. Seed 1 by the pre-registered rule (lowest seed passing canon, no overlap);
s2/s3 are controls (notes/figures/layers-s2-target-labels.jsonl).

**Phase 0:** runs/20261216-075459-s2-phase0-green (4B + A5, refs = S2 crops via `layers.py refs --target`). Chroma matte
8/8 usable at sheet size; s1 of each inspected at full size, usable and pose-matched → picked
(notes/figures/layers-s2-phase0-labels.jsonl).

**Phase 1** (`layers_phase1.py --scene production/layers-s2-scene.yaml`; FLUX 3 plates ×2; arm none only):

| version | coherent |
|---|---|
| controls (S2 s1, s2, s3), blind | 3/3 |
| layered v1 (head-matched placement), blind | **0/2**: floating panda (full-body layer ends above the floor line); straight cut 5 px above the frame bottom under the dragon's chair |
| layered v2 (`fit_bottom`: a target figure that runs off the frame bottom must also run off in the layer; head top kept, scaled about it), **not blind, post hoc** | 1/2: plate s1 yes; plate s2 no (plate gamma 1.6: wall darker and scratchier than the characters) |

- Lesson: head-matched placement works when the figures are cut by a desk (P3), not for a standing figure. Framing
  must be matched too.
- v1 archived in runs/layers/s2/v1-floating/. Codex (notes/codex-review-layers-s2-v2.md): the fit math is right; an
  independent recompose matched the v2 composite with 0 px differing. Proceed as exploratory, with the start selection
  reported as post hoc and non-blind.

**Phase 2** (start = v2 plate s1; 6 instructions; `--rounds 1 --independent --restore`; judge = LOOP_JUDGE). Blind
per-step sheets (scripts/blind_steps.py → runs/layers/s2/phase2/blind-step{1..6}*.png). Labelled by letter before
opening blind-key.json; notes/figures/layers-s2-phase2-labels.jsonl.

| arm | good | 1-vs-1 (seed 101) | blend best-of-4 (steps with ≥1 good) | judge passed |
|---|---|---|---|---|
| layers-none v1 (blind) | 4/6 | 4/6 | – | 5/6 |
| **layers-none v2** (restore-region fix) | **6/6** (2 re-labelled, not blind; 4 carry their blind v1 labels: v1 differed from the recomposite by ≤2 levels there) | 6/6 | – | 6/6 |
| blend (current loop), blind | **0/24** | 0/6 | 0/6 | 13/24 |

- Blend failures:
  - pale washed rectangles with hard edges in most of the 24;
  - broken or stubbed screen frames;
  - ghosted chair arms;
  - in step 2, the panda's pointing finger became a fist (4/4: the edit repainted the pointing hand inside the seam
    region).
- **The judge passed 13 of the 24 bad blend candidates.** Its failures were mostly the DINOv2 identity guard
  (id_drop > 0.05), not the defects.
- **Layers v1 failures were a restore bug, not the matte** (first diagnosed as a matte shadow; wrong).
  - `--restore` pasted the start back outside "judge box (old ∪ new) + 0.05". The judge's dragon box misses the chair
    back that the layer carries, so a translucent sliver of the old chair back stayed in the picture.
  - Fix (iterate.py `layer_move`): the restore and guard region is the moved layer's old ∪ new alpha bbox + 4σ of the
    restore feather. Codex agreed (notes/codex-review-layers-s2-restore.md).
- **Exactness check** (scripts/check_layer_exact.py, runs/layers/exactness-check.log): every candidate vs the pure
  recomposite of its placed layers over the toned plate.
  - v2, both scenes: max |Δ| = 0 for all 9.
  - v1, S2 steps 2 and 5: 8,884 and 8,794 px differ, max 161 (the ghost).
  - v1, P3 steps 1 and 3: ~2.1k px differ, max 95. A faint streak beside the dragon's chair arm, missed in the original
    P3 3/3 labels; revised as minor in notes/figures/layers-phase2-labels.jsonl. P3 v2 (runs/layers/phase2/layers-none-v2) is exact, 3/3.
- Interaction (pointing): it reads in all layered moves. When the panda moves left or the dragon moves right, the
  finger lands at the dragon's snout. It still reads as pointing at the dragon, but the gap is gone. Nothing adjusts the
  gesture to the new layout; a layered move can keep the pixels exact and still change the story.
- Caveats:
  - two panels;
  - one rater;
  - layers-none is deterministic: 1 candidate per instruction against 4 for blend;
  - the S2 start was chosen after a post-hoc placement fix;
  - v2 re-labels of S2 steps 2 and 5 are not blind.
- Codex verification (notes/codex-review-layers-s2-results.md): counts confirmed after 2 wording corrections
  (applied); it re-ran the exactness check: 0 for all 9 v2 candidates.

## Plate tone guard (2026-12-17; plan notes/plan-layers-tone-guard.md, Codex-reviewed)
Plate gamma chosen on the background only (pixels outside the target's judge character boxes + 0.02, same mask on
plate and target) instead of the whole image. Pre-registered guard 0.80 ≤ gamma ≤ 1.25. Layers, placement and plates
unchanged (placement identical in all 6 manifests, checked). Composites in `runs/<scene>/compose-tg/`; one blind sheet
per scene mixing new + old `__none` composites + 3 controls (`compose-tg/blind-sheet.png`). Labels:
`notes/figures/layers-tone-guard-labels.jsonl` (claude-visual, labelled before the key; partial blinding).

| scene | plate | old gamma (whole image) | new gamma (background) | guard | old coherent | new coherent | max px diff |
|---|---|---|---|---|---|---|---|
| P3 | flux3 s1 | 1.60 | 1.45 | fail | yes (mild pasted) | yes (mild pasted, lighter) | 9 |
| P3 | flux3 s2 | 1.45 | 1.20 | pass | yes (mild pasted) | yes (mild pasted, lighter) | 18 |
| P3 | 4b s1 | 1.25 | 1.10 | pass | no (photographic) | no (photographic) | 12 |
| P3 | 4b s2 | 0.85 | 0.75 | fail | no (photographic) | no (photographic) | 12 |
| S2 | flux3 s1 | 0.95 | 0.95 | pass | yes | yes (identical image: tie) | 0 |
| S2 | flux3 s2 | 1.60 | 1.35 | fail | **no** (wall darker/scratchier) | **yes** | 16 |

- Controls 6/6 coherent (3 per scene).
- Background tone: coherent 4/6 vs whole-image 3/6. The one change is S2 flux3 s2 (not → coherent), the plate that
  motivated this step. P3: same verdicts, new walls lighter. 4b plates fail on style, not tone. 6 plates, one tie:
  weak evidence, reported per plate.
- **The guard does not work as pre-registered.** It failed 3 plates: two that I labelled coherent (P3 flux3 s1 at 1.45,
  S2 flux3 s2 at 1.35) and one photographic 4b plate (for the wrong reason). It passed the photographic 4b s1. So
  0.80–1.25 would have dropped the plate this step fixed. Not adopted as a drop rule; the bounds are not re-tuned post
  hoc on these 6 plates.
- `bg_dL` (median background lightness gap after toning) is not a coherence signal either: S2 flux3 s2 got worse on it
  (1.61 → 3.13) while the image went from pasted to coherent; the histogram match, not the median, drove the change.
- Adopted: `--tone bg` for future layered composites. The guard stays logged (diagnostic only).
- Anuj's "looked fine" on the P3 Phase 1 sheet is sheet-level (notes/figures/layers-phase1-anuj.jsonl); my labels were
  6/15 there. Not resolved.
- Codex results check (notes/codex-review-layers-tone-guard-results.md): every number and claim matched the files,
  judge = LOOP_JUDGE. The verdict line says CORRECTIONS but no correction is listed ("no correction needed").

## Phase 3 v1: layer-local removals and expressions (2026-12-17; plan notes/plan-layers-phase3.md, Codex-reviewed)
Same starts as Phase 2. Layers arm: removal = recomposite without the layer (1 deterministic candidate); expression =
4B + A5 edit of the layer's green-key source, restored to the layer's head box + 0.03 (feathered); gesture (S2,
exploratory) = whole layer. Blend arm = the current loop (whole-panel edit + restore). Labels:
`notes/figures/layers-phase3-labels.jsonl` (claude-visual, blind per-step sheets, written before the key; arm,
judge and no-op flag added after). Exactness: 24/24 layer candidates equal their recomposite, max diff vs start
outside the logged region 0 (`runs/layers/phase3/*/exactness.log`).

| step | P3 layers | P3 blend | S2 layers | S2 blend |
|---|---|---|---|---|
| remove the panda | 1/1 | 0/4 (faceless/headless panda) | 1/1 | 2/4 (frame marks, wash) |
| remove the dragon | 1/1 (chair goes too) | 2/4 (empty chair kept; smudge, invented drawer) | 1/1 (chair goes too) | 1/4 (doubled chair, ghost whisker, headless body) |
| make the panda smile | 4/4 | 4/4 | 2/4 (ears washed grey) | 4/4 |
| make the dragon look surprised | 1/4 (paler, 2 not surprised) | 3/4 | 0/4 (all washed pale) | 2/4 |
| point up at the screen (S2, exploratory) | – | – | 0/4 (pale, expression changed) | 0/4 (expression changed / not up) |

- Removals: layers 4/4 (one deterministic candidate each) vs blend 5/16 per candidate, 3/4 steps with ≥1 good.
  Removing a character with the layer also removes its baked props (chairs, P3 laptop); the blend arm's empty chair is
  arguably the better reading for "remove the dragon".
- Expressions: layers 7/16 vs blend 13/16. **Layers lose.** 7 of the 9 layer failures are a pale, washed figure.
  Cause found after unblinding: the edit is tone-matched (`tone_to`) to the WHOLE green-key source, which is mostly
  key; on S2 it picked gamma 0.70–0.85 (lightening) for every surprised edit. The character pixels are not what is
  matched. The other 2 failures did not read as surprised.
- Gesture: 0/4 vs 0/4. Both arms point up (layers 4/4, blend 3/4) but change the panda's expression; layers also wash.
- The pre-registered no-op flag fired on none (mean ΔL 7.3–19.7); every candidate did change, so it is untested on
  a real no-op.
- Judge: passed 0/20 removals in either arm, including the 9 I labelled good. The loop's checks expect both
  characters (flag "characters panda=0"), identity of the removed character (id_drop 0.4–0.74) and no lost objects,
  so **the loop cannot accept a character removal at all**. On expressions it passed the 3 P3 layer candidates that
  were not surprised and failed all 8 S2 surprised candidates (2 good blend).

## Phase 3 v2: character-pixel tone for layer edits (2026-12-17; plan notes/plan-layers-phase3.md "v2", Codex-reviewed)
**Post hoc** (fixes chosen after v1 results) and **partially blind** (new shuffle, but I had seen every blend candidate
in v1). Layers arm re-run with the same seeds and the same expression prompts, so for expressions the only change is
the tone rule: gamma chosen on character pixels inside the edit region, scored after chroma_matte (v1: whole green-key
image). Gesture also gets "Keep the face and facial expression exactly unchanged." Blend candidates are the v1 files.
Labels: `notes/figures/layers-phase3-v2-labels.jsonl`. Exactness: 24/24, outside-region max diff 0
(`runs/layers/phase3/*/exactness-v2.log`).

- Tone: the v1 rule picked gamma 0.70–0.85 for 19/20 edits; the character rule picks 1.0–1.45 for all 20 (the edits
  were not darker than the source; the key dominated the v1 histogram). Logged per candidate (`tone.edit_tone`).

| step | P3 layers v1 → v2 | P3 blend (v2 relabel) | S2 layers v1 → v2 | S2 blend (v2 relabel) |
|---|---|---|---|---|
| make the panda smile | 4/4 → 4/4 | 4/4 | 2/4 → **4/4** | 4/4 |
| make the dragon look surprised | 1/4 → 1/4 | 4/4 | 0/4 → **3/4** | 3/4 |
| point up at the screen | – | – | 0/4 → 1/4 | 0/4 |

- Expressions: layers 7/16 → **12/16**; blend 13/16 (v1 labels) / 15/16 (v2 relabel). The washed-pale failure is
  gone on S2 (0/12 pale) and on the S2 panda. Layers still trail on P3 "surprised": 2 seeds give a non-surprised face
  (amused side glance, worried) — the same raw edits as v1, so a prompt/seed issue, not tone — and seed 103 still
  looks paler (gamma 1.15; the editor redrew the dragon's shading lighter inside the large P3 head region).
- Gate (layers ≥ blend per kind): **not met for expressions** (12 vs 13–15). Met for removals (v1: 4/4 vs 5/16).
- Gesture: layers 1/4 (one keeps the happy face) vs blend 0/4; the face clause helped little (3/4 still change mood).
- Rater consistency: blend candidates relabelled blind in v2 agree with my v1 labels on 18/20; the 2 flips are both
  "surprised" calls (P3 s104, S2 s101), so "surprised" counts carry ±1–2 of rater noise.
- Judge on v2: passed 3/4 P3 layer "surprised" candidates I labelled bad, and failed 2/3 good S2 layer ones.

### Removal-aware re-score (offline, `scripts/rescore_removals.py`, LOOP_JUDGE; `runs/layers/phase3/removal-rescore.jsonl`)
The 20 v1 removal candidates re-scored with the loop's own judge calls, changed only where a removal makes them wrong
(flags for the remaining character, identity of the remaining one, lost objects ignored when their start box lies
inside the removed character's start box + 0.03; fail closed otherwise). Against my labels (9 good, 11 bad):
- with the loop's "any other change?" question: passes 1/20, and it is a bad one (P3 blend: faceless panda head left).
- without it: passes 17/20 = 7/9 good and 10/11 bad. The judge's own "request satisfied" check passes faceless and
  headless leftovers; the remaining-character identity drop is ≤ 0.03 everywhere, so it cannot discriminate either.
- The two good layer removals it still fails lose a baked prop (P3 laptop, S2 chair) whose start box is not inside
  the character's box.
**Conclusion: no removal-aware rule built from these judge calls separates good from bad removals.** The loop is not
changed; character removals stay human-reviewed (the layer removal itself is exact and deterministic).
- Codex results check (notes/codex-review-layers-phase3-results.md): VERIFIED — all counts, gammas, exactness, judge
  model (LOOP_JUDGE in all 6 runs + rescore), test-retest 18/20 and the conclusions; no diff bug found.

## Loop route: layers by default for moves and removals (2026-12-17; plan notes/plan-layers-loop-route.md, Codex-reviewed)
`iterate.py --move-method auto --layers M.json` (opt-in; default stays blend): move/scale/zoom and "remove the
<character>" go to the layer route while the current image is the composite of the current manifest; expressions,
gestures and object edits go to the blend edit; after an accepted blend edit, layer ops fall back to blend
(`layers_disabled`, logged). Every layer candidate writes its own `__layers.json`; an in-loop guard rejects any layer
candidate that does not equal the recomposite of its manifest from the source layers; the start manifest must
recompose to `--start` exactly. Every layer op is HELD for review (removals bypass the judge verdict but are never
"accepted"); a chain stops there and continues in a new run from `held-for-review.png` + `held-for-review__layers.json`.
- Regression: the P3 Phase 2 `--move-method layers` command reproduces the committed layers-none-v2 outputs
  pixel-exactly (max diff 0, steps 1–3), before and after the final fixes. Routing dry check: blend and auto-without-
  layers route every Phase 2/3 instruction to blend.
- Chain validation (`scripts/run_layer_chain.py`, held steps continued WITHOUT human review, for validation only;
  sheet `runs/layers/loop-route/chain-sheet.png`; labels `notes/figures/layers-loop-route-labels.jsonl`, not blind):
  - P3: move panda left → dragon a little smaller → remove panda → move dragon left (a move after a removal) →
    dragon surprised (blend). 4 layer steps held, each held image recomposes from its manifest (max diff 0), each
    in-loop exactness 0; 5/5 good.
  - S2: panda smile (blend, accepted) → move dragon right: layers disabled → blend move, judge passed it, held for
    review; it is bad (broken screen frame, white wash, the pointing finger became a fist). 1/2 good.
  - Practical rule: put layout ops (moves, resizes, removals) before expression edits; after a blend edit every
    later move is a blend move.

## Expression detail prompt (2026-12-17; plan notes/plan-expression-detail.md, Codex-reviewed)
`--expr-detail` appends fixed feature text to the EDITOR prompt only ("Surprised means: eyes wide open with the whites
visible all around the pupils, brow ridges raised high, mouth slightly open."; smile analogue); the judge question is
the plain instruction. New arms `layers-v3` (layer_edit v2 + detail) and `blend-v3`, seeds 101–104, same starts;
historical same-seed controls = Phase 3 `layers-v2` / `blend` (steps 3/4 mapped to 1/2 by instruction + seed).
All four arms relabelled together on one blind sheet per scene/step (seed 20261218; partial blinding, the old arms
were seen before), with the pre-registered criteria (surprised = wide eyes + raised brow ridges; canon; style; nothing
else changed). Labels `notes/figures/layers-expr-detail-labels.jsonl`; sheets `runs/layers/expr-detail/<sc>/blind/`.

| surprised (good/4) | layers-v3 (detail) | layers-v2 | blend-v3 (detail) | blend |
|---|---|---|---|---|
| P3 | 2 | 0 | 4 | 3 |
| S2 | 4 | 3 | 3 | 1 |

- Detail ≥ no-detail in all four cells (13/16 vs 7/16). Smile control: 16/16 in every arm (S2's start already smiles,
  so S2 is a weak control). No canon or wash failures; 3 candidates have very large eyes (borderline on the style
  criterion, kept as pass and noted).
- Exactness: all 16 layers-v3 candidates equal their recomposite and the start outside the region (max diff 0).
- Rater drift: under today's stricter criteria the old arms score lower than in the Phase 3 v2 labels (P3 layers-v2
  1/4 → 0/4, S2 blend 3/4 → 1/4): the main failure is a worried/furrowed face rather than surprise. The comparison is
  within one labelling session; the historical numbers are not comparable with these.
- Judge on surprised: layers-v3 P3 3/4 pass, blend-v3 P3 0/4 (labels 2/4 and 4/4); S2 0/4 and 1/4 (labels 4/4, 3/4).
  The judge is no use for this edit; it stays human-reviewed.
- Exploratory (n=4 per cell, one rater). Decision proposal: turn `--expr-detail` on for expression edits; the route
  stays blend (blend-v3 7/8 vs layers-v3 6/8: no reason to switch).
