# Review request: layered panels, second scene (2026-12-16)
Anuj: "proceed with second scene without my labels". Please verify against the FILES, not this summary.

Read:
- notes/plan-layered-panels.md, section "Second scene" (new), plus the earlier revision and notes/codex-review-layers-results.md
- notes/review-layers-s2.diff (layers_phase1.py --scene support; layers.py refs --target/--prefix)
- scripts/queue_layers_s2.sh (new), production/layers-s2-target.yaml, production/layers-s2-green.yaml, production/layers-s2-scene.yaml
- already run (cheap, reversible): runs/20261216-075006-s2-target (FLUX 3, 4 seeds; target = s1, controls s2/s3),
  its s1 .locate.json (LOOP_JUDGE), data/refs/s2-*.png, runs/20261216-075459-s2-phase0-green (8 layers + mattes),
  notes/figures/layers-s2-phase0-labels.jsonl
- scripts/iterate.py (layer_move, candidates, parse, check) for the Phase 2 instructions

Questions:
1. Does --scene correctly replace every P3-specific constant used by flux3/compose/sheet (target, layers, z, props,
   bg ref, controls, W/H)? Anything still hard-wired to P3 (P3_META, tone, controls glob, masks default size)?
2. Are the 6 Phase 2 instructions parsed as intended by iterate.parse (move/scale/zoom with duo -> layer_move or
   composite) and checked fairly by check()? "make the panda a little bigger" -> kind zoom factor 1.15: does the duo
   path send it to layer_move/composite and check rel > 1.08?
3. Is dropping harmonize and 4B plates on S2 justified by the Phase 1/2 evidence, and is the pre-registration
   (target seed rule, layer pick rule) sound? Anything that makes S2 a weaker test than P3?
4. Any bug in queue_layers_s2.sh (manifest path derivation, ordering, exit handling)?
Reply: AGREE / AGREE WITH CHANGES / DISAGREE, then a FIX FIRST list (blocking) and a NOTES list.
