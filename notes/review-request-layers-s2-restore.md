# Review request: layer-move restore region (2026-12-16)
Verify against the files.
- S2 Phase 2 (runs/layers/s2/phase2/, labels notes/figures/layers-s2-phase2-labels.jsonl): layers-none 4/6 good, blend
  0/24. The 2 layers-none failures (2.B = r1-2-s101 dragon right, 5.A = r1-5-s101 dragon smaller) show a translucent
  sliver of the old chair back left of the chair. Claim: neither layer has alpha there (r1-2-s101__dragon-rgba.png,
  __panda-rgba.png alpha = 0 in x 60-140, y 450-700); the cause is iterate.restore(): with --restore the start image is
  pasted back outside seam_region = judge box (old ∪ new) + 0.05, and the judge's dragon box (x0 0.116) misses the chair
  back that the layer has from x~0.135... please check this claim against the start composite, the manifest
  (runs/layers/s2/compose/plate-flux3__s1__layers.json), loop.jsonl "restored" regions and the images.
- Fix: notes/review-layers-s2-restore.diff: in Tools.layer_move, seam_region = union of the moved layer's old alpha bbox
  (manifest rgba) and new alpha bbox + 0.05. seam_region is also used by the other_change guard (iterate.py ~461/469).
- Plan: re-run only layers-none from the same start into runs/layers/s2/phase2/layers-none-v2, then check exactness:
  every v2 candidate must equal the pure recomposite of its placed rgba layers over the toned plate (max |diff|, expected
  0 or <=1 from the feather), and relabel the 6 (not blind; mapping known) and report v1 and v2 separately.
Questions: is the diagnosis right; is the fix right and complete (feather 0.015*max(W,H) sigma vs 0.05 margin; paths
relative to cwd; the guard); does the same bug affect P3 Phase 2 layers-none (runs/layers/phase2/layers-none) results?
Reply AGREE / AGREE WITH CHANGES / DISAGREE, FIX FIRST, NOTES.
