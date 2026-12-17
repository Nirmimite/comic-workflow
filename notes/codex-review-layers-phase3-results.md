VERIFIED

1. **Phase 3 v1 counts match the labels.** Removals: layers 4/4; blend 5/16, with at least one good candidate on 3/4 steps. Expressions: layers 7/16; blend 13/16. Exploratory gesture: 0/4 for both. The candidate-level done and judge-pass records agree with the section’s claims.

2. **Phase 3 v2 counts match.** Expressions: layers 12/16; blend relabel 15/16. Gesture: layers 1/4; blend 0/4. The 18/20 retest agreement is correct: the two flips are P3 s104 and S2 s101 on “surprised.” The stated post hoc and partial-blinding disclosure also matches the plan and labels.

3. **Tone, no-op, and exactness claims check out.** The 20 v1 edits have whole-image gammas of 0.70–1.10, with 19/20 at 0.70–0.85; the 20 v2 edits have character-pixel gammas of 1.00–1.45. Across 40 edits, mean dL is 4.58–19.73 and no no-op flag fired. The four exactness logs cover 24 layer candidates each across v1 and v2; every recomposite matches, with zero difference outside the logged region.

4. **Judge and removal rescore claims check out.** All six loop start events record `mlx-community/Qwen3-VL-8B-Instruct-4bit`; the rescore records the same judge. The 20 removal candidates score 1/20 with the “other change” check and 17/20 without it: 7/9 labelled good and 10/11 labelled bad. The reported baked-prop failures are consistent with the records.

5. **Conclusions follow the pre-registered gate and observed results.** The layer route meets the removal gate, while it falls short of blend on expressions, so keeping blend for expressions is supported. The rescore does not separate good from bad removals well enough to justify a loop change; retaining human review is consistent with the plan.

6. **I found no diff bug that invalidates these numbers.** The layer edit and exactness-check paths align with the logged candidate outputs and regions, and the rescore is an offline scoring pass. `git diff --check` reported no whitespace errors.