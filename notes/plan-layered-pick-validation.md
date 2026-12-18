# Plan: does the automatic layer pick accept bad layers? (2026-12-18; Anuj: "go with 1")

Screen v1/v2 showed the pick (make_layered.py rules v2: matte, interior green residue, identity margin > 0, DINO
facing) passed a panda layer with an Apple logo and a squat dragon. Calibration used positives only. This run
measures false accepts and false rejects on new, deliberately hard panels.

## Panels (production/layered-validate.yaml, written before any run; stress cases on purpose)
- S6 two-shot: panda left standing pointing at a whiteboard (whiteboard in the plate), dragon right arms crossed.
- S7 two-shot: dragon left handing a smartphone to panda right (prop in a layer: logo risk; hands close).
- S8 single: panda in pure profile facing right, holding a phone (profile comes out 3/4: known weakness).
- S9 single: dragon leaning forward, one claw raised, explaining (wings appeared on "leans over" before).
- S10 single: panda front view, panicked, both paws on his head.
- S11 two-shot: both seen from behind, looking at a large wall screen (rear views: identity and facing are hard).
Pose text for any device asks for a plain unbranded device (the S3 lesson), so logos that still appear count.

## Protocol (labels before the pick is computed)
1. `make_layered.py --steps target,green` for all 6 panels (target + control + 4 green seeds per character).
2. I label every green seed against its target crop from a contact sheet, BEFORE running the pick
   (notes/figures/layers-pick-validation-labels.jsonl, labeller claude-visual). Usable = all of: canon (panda:
   complete spectacles, hoodie, no logo/text; dragon: no clothing, no wings, adult proportions, horns, whiskers),
   facing and pose match the target, no body part cut by the frame, no extra character or scenery.
3. `make_layered.py --steps pick,plates,compose,check,sheet`.
4. Report per seed: pick pass vs my label → false accepts (pass, labelled unusable; the key number), false rejects,
   and per panel whether the PICKED layer is usable. Which rule caught / missed what.
5. Loop check (`--move-method auto`) on each layered panel as before; exactness must be 0.
No threshold is changed during this run. If false accepts are found, a candidate extra rule (e.g. judge yes/no for
logo / wings / clothing on the layer) is proposed afterwards and calibrated on these labels, then tested on fresh
panels, not on these.

## Limits
My labels only (Anuj's requested on the contact sheet); about 6 × 1.7 × 4 ≈ 40 labelled seeds: enough to see
whether false accepts happen, not to estimate a rate precisely.

## Revision after Codex (notes/codex-review-layered-pick-validation.md: AGREE WITH CHANGES), adopted
- The labelling sheet is made by a separate script from the first command's outputs only (target image + the 4 green
  source images per character); pick-sheet.png and pick.json are not opened until labels are written and committed.
- Report seed-level (false accepts / false rejects) and picked-layer usability separately.

## Result (2026-12-18; runs/layers/prod/validate; labels committed in 84e86cf before the pick ran)
Seed level, 36 green seeds vs my pre-pick labels (24 usable, 11 not, 1 uncertain):
| | pick pass | pick fail |
|---|---|---|
| labelled usable | 18 | 6 (false rejects) |
| labelled unusable | 4 (false accepts) | 7 |
| uncertain | 1 (S10 s3) | 0 |
- False accepts: S6 panda s4 (faces left, target faces right; DINO facing margin 0.002, the other 3 seeds were
  caught by facing), S10 panda s2 (torso ends in a cut-off hem: no rule looks at that), S11 panda s1 (no spectacles
  visible: no canon rule), S10 panda s1. The S10 s1 label was my error: I called its elbows cut by the frame, but its
  alpha is 73 px from the left and 66 px from the right edge (measured after the pick); s3's "uncertain" is likewise
  inside (80 / 79 px). With the s1 correction: 3 false accepts, 19 true accepts (20 if s3 counts as usable). Pre-registered numbers stay as the table.
- False rejects: 6 dragon seeds. 4 by interior green residue (0.52–0.99% vs 0.5%: S6 d1/d2, S7 d2/d4) and 2 by the
  top-edge rule (S6 d3, S7 d3: horn tips at the top edge, which I did not see on the sheet, like P3 d3 in calibration).
  Every S4 and S11 dragon seed also failed residue (S11 1.0–3.6%): the grey dragon picks up key spill; the residue
  limit fails 16 of 28 dragon seeds across screen v1 + validation (19/32 with the S3 rerun) and 0 of 28
  panda seeds (0/32).
- Picked layers: S7, S8, S9 usable; S10 usable (s1, by the measured correction; my pre-registered label said not);
  S6 picked panda s4 = a false accept, so the S6 composite has the panda facing the wrong way; S11 not layerable
  (dragon residue; my labels had the dragon unusable anyway, for pose).
- Every emitted manifest recomposes exactly (15/15 max diff 0).
Takeaways (proposals only, to be calibrated on these labels and tested on fresh panels):
1. Facing: the S6 mismatch came from my spec (pose text said "facing left", the target came out facing right). Fix at
   the source: generate the target first, read its facing (DINO mirror or the judge), and write the layer pose text
   from it; keep the DINO check as a backstop.
2. Canon on the layer: a judge yes/no list (spectacles visible, logo/text, wings, clothing) + "does the figure end in a
   cut-off edge"; unknown reliability, so calibrate on these 36 labels + the S3 logo seeds first.
3. Dragon residue: the limit is the main cause of not-layerable panels (S4, S11). Candidate: measure residue after
   despill as visible green, or a per-character limit; calibrate on the 24 labelled dragon seeds.
Loop checks (5 layered panels; S11 not layered): every candidate is a layer op (layer_move / layer_remove) and
exact (max diff 0, check_layer_exact 0 on all 15). Accepted and held for review: S6 move + removal, S7 removal,
S8 move + resize, S10 resize. The judge rejected S7 "move the panda right" and both S9 ops (give_up). By eye, all
three moves were done exactly; S7's handover reads broken once the panda moves (an interaction pose), and S9's
forearms rest on nothing because the target's table is not in the plate (already true of the start composite: a
plate/prop gap the pick cannot see).
Proposal 4: props the pose leans on (tables, desks) must be in the layer or the plate; the spec should say which.
(Codex results check: notes/codex-review-layered-pick-validation-results.md; its 3 corrections applied.)
