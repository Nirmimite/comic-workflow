# Layered panels (plan: notes/plan-layered-panels.md, Codex reviews: codex-review-layered-panels.md, codex-review-layers-phase1.md)

## Phase 0: character mattes (2026-12-15)
- Characters generated alone with the production single route: FLUX.2 klein 4B q8 + A5 step 1320, 4 steps, refs = P3
  crops (data/refs/p3-*.png). 4 seeds per character per background.
  - Runs: runs/20261215-131325-phase0-gen (paper, grey) and runs/20261215-131943-phase0-green (green key).
- Labels: notes/figures/layers-phase0-labels.jsonl. Rubric per matte: outline / face / ears / shading / border. Fail
  closed on any face or outline leak or bite. Labeller: claude-visual (close-up sheets), not human-audited.

| background | matte | panda usable | dragon usable | failure |
|---|---|---|---|---|
| paper | border flood-fill | 4/4 | 0/4 | background inside the whisker loop kept |
| grey | border flood-fill | 4/4 | 1/4 | same |
| grey | flood-fill + enclosed flat key | 2/4 | 4/4 | holes cut in the grey laptop lid |
| **green (#00ff00)** | **chroma key + despill to grey** | **4/4** | **4/4** | none seen; floor shadows dropped |

- The model keeps the characters monochrome on a green key. The art carries no colour, so greenness alone separates
  key from character, including enclosed pockets.
- Side effects:
  - blue jeans (despilled to grey);
  - an Apple logo on one laptop (s3), which is a content defect, not a matte defect;
  - no ground shadow, which is a harmonize job.
- **Gate (≥3/4 per character): passed with the chroma key.**
- **Deviation:** the planned hand-polygon pixel-loss estimate was not done. Evidence is visual only (full-size and head
  close-ups: runs/20261215-131943-phase0-green/out/mattes/{big,zoom-heads}.png).
