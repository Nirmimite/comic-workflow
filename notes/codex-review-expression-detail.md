AGREE WITH CHANGES

1. **Correct the evidence summary.** Phase 3 v2 does not show “surprised” as the weakest edit across both scenes: the panda smile scored 8/8 in layers, while surprised scored 4/8 in layers (P3 2/4, S2 2/4); blend scored 7/8 for surprised after relabeling. In S2, layers v2 improved from 0/4 to 2/4, not 3/4. The two P3 non-surprised layer results are confirmed; describe that as a specific failure pattern, not proof that surprise is uniformly weakest.

2. **Match the planned prompt to the actual routes.** `parse()` routes “make the dragon look surprised” to generic `edit`, so blend uses `Tools.edit`; with `--move-method layers`, `candidates()` selects `layer_edit` for that expression. The plan’s `Tools.layer_edit` route is valid for the layered arm, but `Tools.edit` prompts must actually receive the feature text. A face/look instruction that includes a direction is instead parsed as `face` and sent through `redraw`; the plan doesn’t account for that route. State that scope explicitly or handle and report redraw separately.

3. **Make the prompt comparison interpretable.** Keep the check question unchanged, as proposed: `check()` uses the original instruction for its yes/no and visible-change checks, and changing that would confound the editor intervention. But the “no-detail” comparison is the already-run Phase 3 v2 output, while detail outputs are fresh runs. Describe this as a same-seed, historical-control comparison—not a randomized paired run—and preserve the v2 inputs, seeds, and exact prompts for audit.

4. **Report uncertainty at the right level.** With four candidates per scene/arm, this can identify a large, repeatable within-scene difference; it cannot reliably establish a general prompt benefit. In particular, “detail arms ≥ no-detail arms” is a weak pass rule: one changed label can flip a cell’s result, and one rater’s test-retest flips already affected surprised labels. Report counts per scene and route, keep scene results separate, and treat the outcome as exploratory. The cited 2/20 flips are from the blend v2 relabel comparison; don’t imply they establish reliability for every label or arm.

5. **Strengthen the control for over-steering.** The panda smile is a useful positive control for whether the prompt causes broad regressions, but it does not test whether the *surprised dragon* looks cartoonish or breaks dragon canon. Add a blinded, explicit canon/style review for the surprised candidates, with criteria recorded before unblinding. Keep the smile control, but don’t treat it as sufficient on its own.

**Answers to the questions**

1. Yes: feature text belongs in the editor prompt, while the judge’s check stays tied to the plain user request. This isolates the prompt change. Be sure every intended editor route receives it, and don’t silently include the `redraw` path if it does not.

2. No. The smile control can reveal a broad regression on a different character and expression, but it cannot rule out over-steering specific to the surprised dragon. Add a direct blinded canon/style assessment for those candidates.

The manifest supports the reference-image claim: both approved `dragon-3q-startled` entries were requested as startled but captioned as calm/half-lidded. The plan’s constraint against inventing an unreviewed canon reference is consistent with that evidence.