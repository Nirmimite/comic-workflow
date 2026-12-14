## Fixes 1–6

1. **Agree, with calibration changes.** An outside-region pixel guard can catch collateral edits, but tone matching the whole candidate to the input can create broad lightness differences of its own. Measure Lab L and edge changes separately, exclude a feathered boundary band, and calibrate on human-labeled trial 3 cases. Don’t use SSIM as the sole signal: it can hide small but important line or prop changes.

2. **Change.** Restoring pixels outside the allowed region is a sound way to preserve the rest of the panel, but the allowed mask must include the old and new character regions plus the hole and blend area. A tight mask can clip limbs, props, or redraws; feathering also means the boundary is not strictly protected.

3. **Agree, after mask design is validated.** A seam-band edit limits the editor’s opportunity to redraw unrelated content. Test it with the restored-pixel approach on the known move and resize failures; the current whole-panel blend is a broad failure surface.

4. **Change.** Cross-checking objects can help, but two half-panel crops may exclude a real object or repeat the same judge’s hallucination. Log proposed and rejected items, and require evidence from a crop that actually contains the object; manually curated inventories are a better fallback for these fixed comic scenes.

5. **Agree.** Human verdicts should be the reference for measuring judge behavior. Record requested-change success and collateral regressions separately, then report precision and recall by instruction type and candidate-level counts. Keep a held-out set so the same verdicts aren’t used both to tune guards and to claim performance.

6. **Change.** Versioning code and notes is sensible, but hosting LoRA checkpoints and evaluation images in private HF repos adds exposure and handling costs without helping this loop review. Start with code, prompts, metrics, and metadata in Git; keep weights and images local unless remote backup is an explicit requirement.

## Reviewer questions

- **Pixel guard:** Use a blurred Lab L difference outside the allowed region, but report it alongside an edge-map difference so tone shifts and changed drawing structure remain distinguishable. Exclude the feather band and any regions affected by global tone correction. For each metric, report mean and a high percentile (such as p95) over outside-region pixels; calibrate per operation against human-labeled trial 3 results. SSIM can be a secondary diagnostic, not the primary guard. No fixed threshold is trustworthy before that calibration.

- **Move/resize alternatives:** With the stated hardware and model limits, keep testing rectangular cut/paste plus flat fill, but constrain the blend to a mask covering the old and new regions and their seam band. Use judge boxes only as a starting point, and inspect failures where the box includes a laptop or other prop. A character mask from GrabCut already worsened the result; I would not retry it as the default. FLUX 3 redraw has already changed composition and tone, so retain it only as a fallback for edits where local compositing cannot work.

- **Order and evaluation:** First label trial 3 candidates with human verdicts. Use those to assess and calibrate the outside-region and seam guards before restoring pixels and narrowing the blend. Evaluate the mask changes on the known laptop, whiteboard, and frame-stub failures; then report judge and guard precision/recall by operation and human-judged requested-change success. Keep trial 3 results used for threshold tuning separate from any held-out evaluation.

## Current `iterate.py` bugs and risks

- **Lines 213–218:** `pose_cache` keys on only the first 4,096 bytes of the crop. Different crops can collide and reuse the wrong gesture/expression description. Use a full-content digest or a stable image identifier.
- **Lines 449–450, 470–471:** `base_id` and `base_flags` are measured once from the initial panel, but candidates later in a chained run are compared against that initial identity baseline. Cumulative edits can cause a candidate to fail for prior accepted changes, or an identity regression can be hidden by changes to the reference crop. Compare against the current step’s source, or maintain a clearly defined per-character baseline.
- **Lines 266–270:** Lost-object checks use the last word of the instruction to decide whether an object was requested. This is brittle: wording, plurals, and unrelated edits can suppress or trigger checks incorrectly. Parse the intended object explicitly or remove that text-based exemption.
- **Lines 495–496:** Among passing candidates, `max(..., key=lambda r: -r["id_drop"])` chooses the *smallest* identity drop, but ignores whether the requested edit is better or whether other quality signals differ. It’s not a correctness bug if identity is the only ranking criterion, but the loop should document that choice or use an explicit score.

## Recommended plan

1. Label trial 3 candidates and establish held-out evaluation data.
2. Calibrate separate outside-region lightness and edge guards on human verdicts.
3. Apply old/new-region pixel restoration with a validated feathered mask.
4. Test seam-band blending against the recorded failure cases.
5. Improve object confirmation and log rejected inventory items.
6. Report per-operation human and judge metrics; version code and evaluation metadata locally.