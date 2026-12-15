# Review request: layered panels Phase 1 result + Phase 2 code (2026-12-15)
Phase 1 ran (runs/layers/phase1, log phase1.jsonl).
- v1 composites archived in runs/layers/phase1/v1-gamma-bug/ because the layer tone match pinned at gamma 1.8 (near-black
  characters). v2 turns layer tone off (layers_phase1.py diff).
- Blind labels (mine, by number before opening blind-key.json): notes/figures/layers-phase1-labels.jsonl.
  - controls: 3/3 coherent;
  - FLUX 3 plates: none 2/2, band 1/2, wide 0/2;
  - 4B+A5 plates: 0/6 (photographic, the LoRA style does not hold without characters).
  The harmonize band and wide masks were exact outside the mask (max diff 0).
Phase 2 code: diff in notes/review-layers-phase2.diff:
- iterate.py: `Tools.layer_move`, `--move-method layers`, `--layers`, `--layer-harmonize`;
- `masks()` signature in layers_phase1.py;
- queue scripts/queue_layers_phase2.sh.
Tested: an identity move (scale 1, dx 0) reproduces the start composite bit-exactly for both characters.
Check:
- Is Phase 2 a like-for-like comparison with blend: same start, same dx/scale as candidates(), same guards/judge, same
  restore?
- Bugs in the layer transform (anchor = judge box bottom-centre, matching Tools.composite's bottom-centre anchoring),
  seam_region, harmonize band, rounding?
- Is choosing plate-flux3__s1__none as the locked start OK given the Phase 1 labels?
- Anything that biases the comparison? (Note: layers-none is deterministic, so 1 candidate per instruction.)
