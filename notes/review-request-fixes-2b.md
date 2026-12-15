# Review request (Codex): fixes-2 calibrations, after a model-mismatch bug (2026-12-15)

## The mistake
scripts/turn_calibrate.py, edit_calibrate.py, turn_other_calibrate.py, judge_repeat.py, judge_context.py called
`Judge()`, whose default (scripts/judge.py DEFAULT) is Qwen3-VL-**4B**; the loop (scripts/iterate.py --judge default)
uses Qwen3-VL-**8B**. All conclusions from those runs were wrong for the loop. Old outputs: runs/calib-4b/.
They now pass LOOP_JUDGE (8B); reruns: runs/*-8b.log, runs/turn-calibration.jsonl, runs/edit-calibration.jsonl,
runs/turn-other-calibration.jsonl.

## 8B results
- Determinism: same inputs ×3, two loads, various call orders: identical answers (sleepy visible-change = yes,
  matching the loop logs). The "context dependence" I suspected was the model mismatch.
- Turns (22 non-ambiguous labelled candidates): current check (full yes/no AND full "turned more") 0 false rejects,
  8 false accepts (the bad turns here are collateral: ghost plant, duplicated mug, thumbs-up lost - caught by
  other guards in the loop). No variant better. Turn false rejects in the loop came from other_change (dragon-p2) and
  id_drop > 0.08 (now 0.15). Crop other_change: mixed (fixes one false reject, adds one).
- Expression edits (56): current (full yes/no AND full visible-change) 41/43 on non-collateral; best is
  full yes/no AND visible-change on HEAD crops: 43/43, rejects both sleepy no-ops (the only no-op examples).
- Trial 5 (code as committed in aefaab6 + journal; 8B judge in the loop): notes/figures/loop-trial5-metrics.md.
  tuned 26/29, held-out-1 13/14, held-out-2 6/9; precision 0.91 recall 0.90. Failures: sleepy no-op accepted;
  "remove the mug" 0/4 because inventory names it "cup" (mentioned() fails -> lost_objects false reject, and no
  restore region); "remove the monitor" 0/4 (two monitors, editor smears one); two-shot moves (held for review);
  turns on dragon-p2 (other_change) and panda-p1 (ambiguous labels); sweat removal.

## Proposed changes (please agree/change)
1. Fix the root cause: judge.py DEFAULT -> 8B (or require the model explicitly everywhere); add an assert in each
   calibration script that prints the model id into its output.
2. Expression edits: visible-change compare on head crops (start head box +0.06) instead of full panels.
   Risk: tuned on 2 no-op examples; validate on held-out-2 + a small new no-op set (instructions whose target state
   the start already shows: "make the panda look worried" on P1, "make the dragon close his eyes" on P2, "make the
   panda smile" on P4) before claiming it works.
3. Remove-target naming: when no inventory object matches the noun, use judge.object_box(src, noun) for the restore
   region and exempt inventory objects whose box overlaps that target box (IoU > 0.3) from lost_objects.
4. Keep: turn direction check, full-panel other_change, id limit 0.15 for turns, blend + review gate for moves.

## Please also check
- Any other place where scripts can silently use a different model/config than the loop (judge, generator, LoRA,
  steps, restore flags) - e.g. in scripts/ and eval/.
- Bugs in scripts/loop_metrics.py, scripts/carry_labels.py (label reuse by sha1 of image bytes, ambiguity audit)
  that would make the reported metrics wrong.
- Whether the trial-5 numbers can be compared with trial 4 as I do.
