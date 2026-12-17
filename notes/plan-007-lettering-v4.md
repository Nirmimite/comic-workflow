# Plan: 007 lettering v4, the in-art text the original has (for Codex review, 2026-12-17)

Anuj: "run next steps" → backlog item "007 lettering polish". Base: production/007-lettering-v3.yaml →
notes/figures/007-local-lettered-v3.png. Compared with the published page (comics/2026/05/007-lgtm/comic.png), v3 lacks
the prop text and hides the whiteboard's DEPLOY row (drawn in ink over the panda's dark ear, so it is invisible).

## Changes (scripts/letter_page.py + production/007-lettering-v4.yaml; art unchanged, no model call except the
## existing judge boxes for balloon placement, same JUDGE_MODEL default as v3)
1. New overlay `label`: words drawn in ink inside a prop box (centred lines, optional rotation), multiplied onto the
   art and softened like `screen`, so it reads as printed on the prop. Used for:
   - p1 mug (x .758 y .905 w .040 h .075): "DEBUG / SLEEP / REPEAT"
   - p2 mug (x .462 y .655 w .055 h .085): "COMPOSE / DON'T / COMBAT"
2. New overlay `note`: a pale paper square with a soft shadow and ink text, rotated a few degrees. p1, on the lower
   right of the dark code screen (x .905 y .690 w .080 h .110, where the screen has no code lines):
   "FIND THE / HALLUCINATED / VARIABLE".
3. p3 whiteboard: overlay height .254 → .195 so all four rows (incl. DEPLOY) end above the panda's head (≈ .605).
4. Words copied from the published page. Balloons, captions, footer unchanged (same auto-placement inputs).

## Not doing, with reason
- Book spines (p2 "SYSTEM DESIGN / DISTRIBUTED SYSTEMS / REALITY CHECKS"): our books show page edges to the viewer;
  the spine faces are ~70×45 px at panel scale, too small to letter legibly.
- p2 poster "FOCUS ON INTENT…": the p2 art has a window, no wall to hang it on (would mean new art).
- p3 books, p4 "</>" mug: those props are not in our art.
- p2 tail length: left as is (v3 decision).

## Checks
- Render v4 + side-by-side with the original; verify by eye at full resolution: labels inside their props, legible,
  nothing covers a face; DEPLOY readable; balloon placement identical to v3 (placement log diff).
- Codex reviews the diff and the placement-log diff; I record what still differs from the original.

## Revision after Codex review (notes/codex-review-007-lettering-v4.md: AGREE WITH CHANGES), adopted
1. Placement kept identical: new overlays carry `avoid: false`; the whiteboard keeps its v3 box as `avoid_box`.
   runs/007-lettered-v4/page-placement.json is byte-identical to v3's.
2. Geometry: the last whiteboard row (unboxed DEPLOY) ends at .6035 of the panel, above the panda's head.
3. Renderer work: `label` and `note` drawers + dispatch (unknown types now fail loudly).
4. Checked by eye at full resolution: labels inside their mugs and legible, note on the empty part of the code screen.
Diff review (notes/codex-review-007-lettering-v4-diff.md) asked to clip the note to its panel and the label to the
page: done (`in_panel`, `_clip_composite`); the render did not change (0 pixels), confirmed FIXED by Codex.

## Result
notes/figures/007-local-lettered-v4.png (+ -vs-original). Still different from the original: book spine titles,
the "FOCUS ON INTENT" poster, p3 books, p4 "</>" mug (not in our art); p2 tail length; the whiteboard is smaller than
the original's, so its step text is small.
