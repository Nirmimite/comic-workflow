AGREE WITH CHANGES

1. **The false accept protocol is sound in principle.** Labeling every candidate before evaluating the pick, fixing the usability criteria in advance, and keeping the thresholds unchanged makes this a prospective check of rules v2. Keep the after-the-fact rule proposal separate and evaluate it on fresh panels, as planned.

2. **The two commands can run sequentially, with the existing outputs in place.** `target,green` creates the target, control, green-layer, and matte files. The second command’s `pick` step reads those files, writes `pick.json` and `scene.yaml`, and then `plates`, `compose`, `check`, and `sheet` run in order. If a panel has no passing layer, `panel()` returns “not layerable” immediately, so its later steps are skipped.

3. **The planned pre-pick contact sheet is not produced by the first command.** Target crops are extracted during `pick`, and `pick` also creates `pick-sheet.png` with rule pass/fail labels and a `PICK` marker. That sheet would reveal the selection before labeling and undermine the blind comparison. Create a neutral sheet and target crops from the first run’s outputs before running `pick`, or add a preparation step that does so without computing or displaying pick results.

4. **Report seed-level and picked-layer results separately.** False accepts are passing seeds labeled unusable; false rejects are failing seeds labeled usable. Also report the usability of each selected layer and the per-panel outcome. With about 40 candidates and one rater, this can reveal false accepts but won’t estimate their frequency precisely.