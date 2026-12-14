# Plan: fix the edit-loop issues (for review by Codex, 2026-12-14)

Context: `scripts/iterate.py` is a local generate→judge loop for comic panels (Dev Panda & Vibe Dragon, graphite
style). Editor = FLUX.2 klein 4B q8 + our A5 LoRA (mflux, edit mode, 4 steps). Judge = Qwen3-VL-8B 4-bit
(`scripts/judge.py`: yes/no, two-image compare, JSON locate boxes, canon checklist). Identity = DINOv2 margin vs
reference crops. All on an M5 Pro 24 GB; one image model in memory at a time. Constraints: local only, no 9B models,
FLUX.2 4B and FLUX 3 Klein only for generation; judge flags are warnings, not ground truth.

## Evidence so far
- Trial 2c (13 instructions): judge accepted 10/13, 8 clean by eye. Two correct rejections. Failures: turns lose
  gesture/expression and lighten tone; a move left a cut stub the seam guard missed; one false rejection from a
  hallucinated object ("window") in the inventory.
- Today, smoke tests (1 candidate each):
  - Tone match after every editor call (gamma curve on Lab L, paper range protected, gamma chosen to match the input's
    lightness histogram): tone distance 0.87→0.68 and 0.72→0.35. Kept.
  - Pose-preserving turn: judge describes expression + hands on the crop ("serious, right hand pointing finger up,
    left hand resting on desk"), restated in the edit prompt → the raised finger survived the turn. New `pose_lost`
    compare guard. Kept.
  - GrabCut silhouette paste + OpenCV Telea inpaint of the vacated hole + close-up blend edit: WORSE (duplicated
    laptop, smeared/extended whiteboard frame), and all guards passed it. Reverted to the rectangle paste + flat fill
    + whole-panel blend.
  - Seam guard asked on a close-up crop of the touched region: caught a torn whiteboard corner that the whole-panel
    question missed. Kept. Still misses a small frame stub and a redrawn laptop on moves.
- Trial 3 is running now: 32 instructions that each ask for a real change, 4 panels (scale 8, zoom 4, move 2,
  turn 5, expression/object edits 13), 2 candidates × 2 rounds, independent.

## Proposed next fixes (in order)
1. **Structural guard without the judge (pixels outside the target).** For layout/turn edits the change should stay
   inside the target character's region (old ∪ new box + margin). Compute a per-pixel difference map (Lab L after
   tone match, blurred) between start and candidate *outside* that region; fail if the mean/percentile change is over a
   threshold calibrated on trial 3 accepts vs. my visual verdicts. Catches redrawn laptops, smeared whiteboards and
   tone shifts that the VLM misses. Also: for expression edits, the region is the target's head box.
2. **Restore untouched pixels.** After a layout/turn/expression edit, paste the start image back everywhere outside the
   allowed region (feathered), so the editor can only change what it is meant to. This removes the "other change"
   class at the source instead of detecting it. (Crop-turn already does this; extend it to composites, by limiting the
   blend to the seam band, and to whole-panel expression edits, by limiting to the head/body box.)
3. **Seam band edit instead of whole-panel blend.** Blend only a band around the paste edges + the vacated hole (mask
   from the two boxes), then (2) restores the rest. Smaller region means the editor sees context but can't rewrite
   the laptop/whiteboard.
4. **Inventory hallucinations.** Keep the per-object yes/no confirm, and also require each listed object to be
   confirmed on two different crops (left/right halves) or drop it; log dropped objects.
5. **Evaluation honesty.** Add my visual verdicts for trial 3 as `notes/figures/loop-trial3-human.jsonl` and report
   judge precision/recall vs. human per instruction type, not just judge pass rate.
6. **Check-in.** Local git repo for code + notes (images, datasets, LoRAs excluded); LoRA checkpoints and the
   eval set to private HF repos (user's existing login).

## Questions for the reviewer
- Is a pixel-difference guard outside the allowed region sound for this setup, or will tone-match/denoise noise make
  it useless? Better metric (SSIM on L, edge maps)?
- Any better approach than paste/blend for per-character move/resize in a two-shot with a 4B editor and no inpaint
  model? (FLUX 3 Klein redraw with bboxes changed composition and tone in trial 2b.)
- Anything in the order or the evaluation you would change?
