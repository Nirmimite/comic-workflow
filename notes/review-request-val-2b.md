# Review request (Codex): fixes-2b validation conclusions (2026-12-15)
Data: runs/val-2b/*/loop.jsonl (8B judge; check runs/val-2b.log / iterate --judge default = judge.LOOP_JUDGE),
labels notes/figures/val-2b-human.jsonl (claude-visual, head close-ups for no-ops), queue scripts/queue_val_2b.sh.
Claims:
1. No-op instructions (start already shows the state: dragon sleepy, dragon close eyes, panda-p1 worried, panda-p4
   smile): 10 candidates, all bad by eye (unchanged); judge passed 7 -> every no-op instruction still ends accepted.
   Head-crop visible-change rejected 3/10. Conclusion: no-op detection is NOT solved; keep head-crop (no control
   false rejects: 18 controls, 17 good, 17 passed, 0 good rejected); report as an open limitation of the 8B judge.
2. edit_precheck said "already satisfied" on all 4 no-op instructions, but also on "remove the mug" and "make the
   dragon frown" here, and in trial 5 on "remove the laptop", "make the dragon look angry", "make the panda look
   surprised" -> too noisy to gate on; keep logged only.
3. "remove the mug": fixed via judge.object_box fallback (2/2 good accepted; trial 5 was 0/4).
   "remove the monitor": still 0/4 (editor smears one of two monitors) -> editor limitation.
Please verify against the files (labels vs images where you can, judge model, counts), say agree/change, and list
anything I'm misreading. Under 350 words.
