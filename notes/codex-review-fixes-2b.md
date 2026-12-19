## Point-by-point

1. **Change.** The default mismatch is real: [`judge.py`](../scripts/judge.py#L28) defaults to 4B, while the loop defaults to 8B. But the claim that *all* calibration conclusions used 4B is contradicted by the files: the current calibration scripts explicitly pass `LOOP_JUDGE` (8B), their outputs are named `*-8b`, and repeat/context logs show 8B answers. Historical 4B results should be discarded; the supplied 8B evidence supports the reported repeatability, though it doesn’t prove universal determinism. Change the default or require an explicit model. Record and assert the model ID in each calibration’s output; current JSONL rows omit it.

2. **Agree, with caveat.** The calibration supports `full_yes AND head_vis` at 43/43 on the sampled expression edits and rejects both observed sleepy no-ops. That’s a small, tuned sample, so validate against held-out-2 and the proposed new no-op cases before adopting it. The logged head crop is located once from the start image and reused for the candidate; confirm it still covers the face after edits.

3. **Agree, cautiously.** “Cup” versus “mug” can make `mentioned()` fail, blocking both lost-object exemption and restore-region selection. A judge-proposed box could help, but IoU > 0.3 may exempt a different overlapping object. Check the target box and overlap behavior on the monitor and mug cases before relying on it.

4. **Agree.** Keep the listed turn and move safeguards: the turn calibration shows false accepts, full-panel `other_change` has mixed results on crops, and two-shot moves are visibly held for review in trial 5.

## Other findings

- Loop run logs confirm 8B for both trials 4 and 5. Generator settings also appear consistent in [`iterate.py`](../scripts/iterate.py#L36): A5 step-1320 LoRA, FLUX.2 4B with 8-bit quantization and 4 steps for edits; FLUX 3 with 8-bit quantization and 16 steps for redraws. Still, these are hard-coded separately from batch generation, so future drift is possible.
- Trial 5 and trial 4 are **not a clean before/after comparison**: trial 5 adds held-out-2 instructions and review gates, and changes guards. Shared-set figures are descriptive, not an isolated measure of the trial-5 fixes.
- [`loop_metrics.py`](../scripts/loop_metrics.py#L14) assigns split at instruction level but candidate precision/recall across all candidates, so those candidate metrics mix tuned and held-out data. Its “good” instruction count excludes ambiguous labels, while the instruction total includes them.
- [`carry_labels.py`](../scripts/carry_labels.py#L16) correctly requires byte-identical images for label reuse. However, ambiguity is filtered by **path**, not hash; an ambiguous image copy at another path could inherit a label. Filter ambiguous hashes too.

