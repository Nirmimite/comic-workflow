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
