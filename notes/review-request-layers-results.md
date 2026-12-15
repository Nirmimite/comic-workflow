# Verification request: layered panels Phase 0-2 results (2026-12-15)
Verify every count and claim in notes/figures/layers.md against the files, not my summary:
- notes/figures/layers-phase0-labels.jsonl;
- notes/figures/layers-phase1-labels.jsonl + runs/layers/phase1/blind-key.json + phase1.jsonl (exactness, gammas,
  plate_props);
- notes/figures/layers-phase2-labels.jsonl + runs/layers/phase2/blind-key.json + runs/layers/phase2/*/loop.jsonl
  (judge pass, accepted images).
Also check that the model/config in the logs matches the loop's (LOOP_JUDGE 8B, 4B q8 + A5 step 1320, 4 steps; FLUX 3
q8 16 steps). Flag overclaims, and say what the next step should be (Phase 3 per the plan, or more evidence first).
