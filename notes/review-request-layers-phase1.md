# Review request: layered panels Phase 0 result + Phase 1 code (2026-12-15)
Plan: notes/plan-layered-panels.md (incl. "Revision after Codex review").
Phase 0 result (claude-visual): border flood-fill matte works for panda but keeps background enclosed by the dragon's
whisker loops (fails the face/outline rule); grey key bit holes in the grey laptop lid. A green chroma key
(production/layers-phase0-green.yaml, run runs/20261215-131943-phase0-green) + `chroma_matte` in scripts/layers.py gave
8/8 usable mattes by eye (whisker pockets transparent, face/glasses/laptop intact, no fringe; floor shadows dropped).
Deviation: the hand-polygon pixel-loss estimate was not done.
Phase 1 code to review before running: scripts/layers_phase1.py, scripts/queue_layers_phase1.sh.
Check: does it implement the revised Phase 1 (plates on 4B+A5 and FLUX 3, controls replaying P3's real finishing chain,
head-matched placement with LOOP_JUDGE, explicit z, tone, harmonize none/band/wide with exactness check, blind sheet)?
Bugs (geometry, masks, tone, paths, model/config mismatch vs the loop: 4B q8 + A5 step 1320, 4 steps; FLUX 3 q8 16
steps as in P3's meta)? Anything that would make the comparison unfair?
