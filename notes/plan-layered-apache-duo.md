# Plan: layered two-shots on the Apache-2.0-only stack (2026-12-27)

Anuj: "do the next steps" (after my proposal to test the layered route on the failing two-shot scenes, then a small
blind round). Spec, written before any run: `production/layered-apache-duo.yaml`.

## Why
prod-blind (journal 2026-12-25): the new 4B-only two-shots were rejected 7/20 (old 0/20): character blending, Dragon in
a hoodie, Panda with a dragon tail, extra hands, a fin. The old two-shots used FLUX 3 boxes, which are retired. The
layered route draws each character alone (single-character 4B, which held up in prod-blind), so features cannot blend.

## Cells (pre-registered)
- rescue: every new-arm two-shot the author rejected: e08 s7, e08 s42, e11 s7, e11 s42, e12 s42, e13 s7, e14 s42.
- control: for each other two-shot scenario with a usable new-arm cell, its first usable seed: e07 s7, e09 s7, e16 s42.
The rescue cells are selected on failure, so any improvement there partly regresses to the mean; the controls and the
blind comparison against the flat image of the same cell are the check. 10 cells, descriptive only (no test).

## Run
Superseded by the ordered sequence in Revision 2, point 6 (target step, `--check-targets` gate, then
green,pick,plates,compose,check without sheet). Sequential, one model in memory at a time, every step through run.py
telemetry (project dpvd-loop). A panel that is not layerable or fails is recorded and the others go on; its
production output would be the flat image (counted as no change).

## Blind round "layered-blind"
- 10 cells x 2 arms (flat = the prod-blind new-arm image; layered = the composite or its fallback) = 20 items, shuffled
  ids l01-l20, key in runs/layered-blind/ (not read before labelling). Composites are 1024x1024 like the targets.
- Same page and checks as prod-blind (`blind_label_server.py --set layered-blind`, `blind_label_score.py --set
  layered-blind`). Claude labels all 20 blind first (claude-visual), Anuj reviews from those suggestions.
- The flat images were already seen in prod-blind (by both raters): disclosed; the layered ones are new, so the arm
  is guessable from memory. This is a rescue check, not an unbiased estimate.
- Reading (stated before results): rescue works if most of the 7 rescue cells are not rejected in the layered arm and
  the canon failures (blending, clothing, extra limbs) are gone; the route costs something if controls drop or
  "matches the scenario" falls (contact poses: hand on shoulder, handing a laptop, leaning over).

## Known risks
- 4B plates: in Phase 1 the 4B + A5 plates were 0/6 coherent (FLUX 3 plates were used). Unknown without the LoRA.
- The judge locates heads in the flat target; on blended targets (e11) it may fail, and the panel fails closed.
- Contact between characters is drawn in separate layers and may not meet.
- The pick sheet is a mandatory human review in production; here the blind labels take its place (pick sheets are
  kept for the record).

## Revision 1 (Codex plan review r1: FAIL; all points addressed before any run)
1. Placement: compose anchored layers at the flat target's judged heads, so a failed layout (e08: sides swapped;
   e11: hybrids) would be copied. New opt-in `anchor: bbox` (make_layered spec) -> scene `anchor_boxes`: each layer's
   alpha bbox is fitted inside its scenario box (aspect kept, centred in x, bottom on the box bottom); the target is
   then used for tone only, `fit_bottom` is off, and in the pick the DINO facing margin is logged only (no gate, no
   flip; a target the judge cannot read is allowed). Per-layer `box` overrides an eval box that is a head region
   (e12 Dragon: full body behind Panda, [0, 300, 1000, 950]). Defaults (no `anchor`) are unchanged.
2. bg_ref_box: re-chosen by eye on a 10% grid so no crop contains a character (e12's old crop had the fin, e14's the
   horn tips).
3. Plates: `plate_require` (judge count >= 1) for the object the scene needs: desk (e07, e09, e12, e13), screen (e14);
   a plate without it fails, as one with a duplicated layer prop does. Desks are still not aligned to hands or laptops,
   and contact (hand on shoulder, laptop handover, back to back) is not guaranteed: a known limit, scored blind.
4. Blind bundle: `scripts/build_layered_blind.py` builds it from status.json: only panels that ended "layered" enter
   (2 items per cell: flat, layered); others are recorded in the key as not layered (production would ship the flat
   image, so nothing to compare: counted as no change). It refuses if a regenerated target is not byte-identical to
   the prod-blind flat image. The sheet step is not run.
5. Reading, tightened: a cell is rescued only if the layered arm is rated better than the flat arm in this round AND
   the original defect (prod-blind note) is gone (from the labels' notes as well as the ticks). usable and fix are
   reported separately. Controls: layered must not be rated worse.
6. Licence: models in the run are FLUX.2 klein 4B (Apache-2.0), DINOv2-small (Apache-2.0) and Qwen3-VL-8B (local
   judge, inference only); nothing is trained. Claude's labels are ratings, not generation.

## Revision 2 (Codex plan review r2: FAIL; addressed before any run)
1. bg_ref_box re-chosen for e11 s7, e11 s42, e13 s7, e07 s7, e09 s7, e16 s42 and checked at full resolution
   (scratchpad la-bgcrops*.png): no character pixels, no bubble, no text.
2. Contact: per-layer `align: left|right` puts a layer's spare box width on the side away from its partner (e08,
   e11, e16, e09 Panda); e11 and e16 boxes now overlap (e11 Dragon [60, 40, 1000, 560], Panda [300, 470, 1000, 960];
   e16 Panda [250, 40, 1000, 520], Dragon [150, 480, 1000, 960]).
3. Tone in anchor mode: the plate's background tone is matched only on the bg_ref_box crop (verified clean), not on
   "everything outside the placement boxes". Exactness is still enforced by the `check` step.
4. Anchor mode diagnostics never gate: a failed target locate, a failed layer locate (layer_head = None) or a DINO
   facing error is logged, not a failure.
5. plate_require uses a strict count (the whole answer must be a non-negative integer); e09 also requires a monitor.
6. Readout and run sequence (one list, in order):
   a. `run.py ... -- make_layered.py production/layered-apache-duo.yaml --out runs/layered-apache-duo --steps target`
   b. `build_layered_blind.py --check-targets`: all 20 target/control images byte-identical to prod-blind, else stop.
   c. `make_layered.py ... --steps green,pick,plates,compose,check` (no sheet).
   d. `build_layered_blind.py` (checks every image exists before writing), Claude labels blind, Anuj reviews,
      `blind_label_score.py --set layered-blind`.
   e. Readout table over all 10 cells, written with the key: for each of the 7 rescue cells: layered? / flat verdict
      / layered verdict / original defect (prod-blind note) gone? / rescued (better AND defect gone); a not-layered
      cell is "no change (flat shipped)" and counts as not rescued. For the 3 controls: same columns, "worse?" instead
      of "rescued". Totals: rescued x/7, controls worse y/3, usable and fix reported separately.

## Revision 3 (Codex r3: FAIL on two small points; fixed)
- A judge answer that names a character without a box no longer aborts the pick in anchor mode; target-locate
  errors are logged.
- If no panel is layered the builder still writes the key (not_layered) before exiting.
- The Run section now points at the ordered sequence.
- Codex plan review r1-r4 FAIL (placement from the flat layout, crops, contact, tone mask, gating, parser, readout), r5 PASS. Committed before any run.
