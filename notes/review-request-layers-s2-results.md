# Verify results: layered panels, second scene (2026-12-16)
Check every number and claim in notes/figures/layers.md section "Second scene S2" and the journal entry
"2026-12-16 — layered panels, second scene" against the FILES (not this summary):
- labels: notes/figures/layers-s2-target-labels.jsonl, layers-s2-phase0-labels.jsonl, layers-s2-phase1-labels.jsonl,
  layers-s2-phase2-labels.jsonl, layers-phase2-labels.jsonl (appended revision rows)
- keys: runs/layers/s2/v1-floating/blind-key.json, runs/layers/s2/blind-key.json, runs/layers/s2/phase2/blind-key.json
- loops: runs/layers/s2/phase2/{layers-none,layers-none-v2,blend}/loop.jsonl, runs/layers/phase2/layers-none-v2/loop.jsonl
- run dirs (stdout.log has the judge model): runs/20261216-* matching s2-*, phase2-layers-none-v2
- exactness: runs/layers/exactness-check.log (re-run scripts/check_layer_exact.py if you can, read-only)
Also confirm the model/config: judge = judge.LOOP_JUDGE (Qwen3-VL-8B-Instruct-4bit) in every Phase 2 run, editor 4B q8 +
A5 LoRA 4 steps for blend, FLUX 3 q8 16 steps for the target/plates.
Reply: CONFIRMED / CORRECTIONS (list each wrong number or overclaim with the file that shows it).
