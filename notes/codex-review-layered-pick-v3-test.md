CORRECTIONS NEEDED

1. The recomputed pick table matches: among 20 labelled usable seeds, 19 passed and one failed (S12 dragon seed 1, identity margin −0.0482). Among four labelled unusable seeds, three passed (S14 dragon seeds 2–4) and one failed (seed 1, top-edge rule). The pre-pick labels are present in commit `65c6030`, dated 10:40:55 IST; run events start after that. `make_layered.py` has no diff from `08ab742` through the run’s current history.

2. Correct the loop summary’s “S12 move + removal” and “S14 removal” wording if it implies those removals were accepted or held for review by the judge. The logs show S12’s panda move was accepted with `needs_review: true`; “remove the dragon” was held at the layer-removal step. S14’s dragon move was rejected (`give_up`); “remove the panda” was held at the layer-removal step.

3. Qualify the conclusion that v3 “removes the v2 false rejects.” These artifacts verify the v3 outcomes, but by themselves do not compare them with v2.