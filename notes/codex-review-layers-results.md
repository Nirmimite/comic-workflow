## Verification

**Phase 0 counts match the labels.** For the green chroma matte, all 4 panda and all 4 dragon labels are usable. The other table counts also match: paper flood-fill—panda 4/4, dragon 0/4; grey flood-fill—panda 4/4, dragon 1/4; grey key—panda 2/4, dragon 4/4. The ≥3/4 gate passes for both characters with chroma key. This is visual-only evidence; the planned hand-polygon pixel-loss estimate was not done.

**Phase 1 label counts match.** The 15-image blind sheet has 3/3 coherent controls, 2/2 FLUX 3 plates without harmonizing, 1/2 FLUX 3 band-harmonized, 0/2 FLUX 3 wide-harmonized, and 0/6 4B+A5 plates. The four FLUX 3 plate inventories each report zero chair, dragon, laptop, panda, and person, with no duplicates. All 8 harmonize log entries report `max_abs_diff_outside_mask: 0`. The compose manifests also document the v1 gamma bug and v2 layer-tone-off setting.

**Phase 2 counts match the labels and loop logs.** The blind labels total 27: layers-none 3/3 human-good and 3/3 judge-pass; blend 0/12 human-good and 12/12 judge-pass; layers-band 0/12 human-good and 12/12 judge-pass. The logs contain 3, 12, and 12 candidates respectively, all marked pass. The `3/3` layers-none primary count is one candidate per instruction; the additional 1-vs-1 comparison uses seed 101 and is also 3/3. The three arms share the same logged start image. The labels substantiate the reported blend defects and the band halos/auras. Judge passage does not establish visual quality.

**Model and config:** The Phase 0 sample metadata confirms `flux2-4b`, q8, 4 steps, and `A5-step0001320.safetensors`. Phase 1 generation logs confirm FLUX 3 q8 at 16 steps and 4B q8 with A5 at 4 steps. Judge calls in the Phase 1 logs name `mlx-community/Qwen3-VL-8B-Instruct-4bit`. Phase 2 loop entries record pass results but do **not** identify the judge model/config, so the 8B judge configuration for those results is not independently verifiable from the specified loop logs.

## Corrections and next step

Phase 1 is a **provisional screen**, not the planned final go/no-go: the plan calls for Anuj to label the sheet too, and those labels are still pending. Phase 0 also lacks the planned pixel-loss estimate. Phase 2’s no-harmonize arm has only one candidate per instruction, so its 3/3 result is narrower than the 12-candidate blend and band results.

I recommend **more evidence before Phase 3**: obtain Anuj’s Phase 1 labels, add Phase 2 no-harmonize candidates if a comparable candidate count is needed, and record the Phase 2 judge/config in the run logs. The current results support continued feasibility work, but do not fully satisfy the plan’s evidence gates.

**Verdict: CORRECTIONS** — Phase 2 judge configuration is not verifiable in the specified logs; Phase 1’s required Anuj labels are pending; Phase 0’s planned pixel-loss estimate is absent; Phase 2 no-harmonize has only 3 candidates versus 12 in the other arms.