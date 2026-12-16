# Review request: S2 compose v2 (fit_bottom) before Phase 2 (2026-12-16)
Verify against the files.
- S2 Phase 1 v1 (runs/layers/s2/v1-floating/, labels notes/figures/layers-s2-phase1-labels.jsonl rows 1-5): both layered
  composites failed (floating panda above the floor line; straight cut 5 px above the frame bottom under the dragon's chair).
- Fix: notes/review-layers-s2-v2.diff (scripts/layers_phase1.py, FIT_BOTTOM via scene key fit_bottom, off for P3):
  if the target figure's judge box reaches the frame bottom (>= 0.98) and the head-matched layer ends above H+2, keep the
  head top and head-centre x and scale until the alpha bottom is at H+2. Logged per layer as "fit".
- v2 output: runs/layers/s2/compose/*__layers.json (+ runs/20261216-080436-s2-compose-v2), labels rows 6-7 (not blind).
- Next: Phase 2 via scripts/queue_layers_s2.sh phase2 runs/layers/s2/compose/plate-flux3__s1__none.png
  (6 instructions, layers-none 1 candidate, blend 4 candidates).
Questions:
1. Is the fit_bottom math right (scale about the head top; x kept on the head centre; uses the layer alpha bbox in
   layer px)? Any case where it shrinks a layer or misplaces it? Does iterate.layer_move reproduce the v2 composite
   exactly (identity move: it re-reads scale/x/y from the manifest)?
2. Is it acceptable to proceed to Phase 2 from the v2 s1 composite given the fix was post hoc and the v2 labels are not
   blind? How must this be reported?
3. Anything else blocking Phase 2?
Reply: AGREE / AGREE WITH CHANGES / DISAGREE, FIX FIRST list, NOTES list.
