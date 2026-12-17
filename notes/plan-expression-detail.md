# Plan: make "surprised" edits reliable with an explicit-feature prompt (for Codex review, 2026-12-17)

Anuj: "run next steps" (step 2 after Phase 3). Evidence (notes/figures/layers.md Phase 3 v1/v2): "make the dragon look
surprised" is the weakest edit. P3 layers v2 1/4 (two seeds give an amused side glance / worried face), S2 layers v2
3/4, blend 3–4/4 per scene; my own labels flip on "surprised" (2/20 test-retest flips, both surprised calls).

## Why not a reference image
No surprised dragon exists to use as a reference: the two dataset images of cell `dragon-3q-startled` (approved by
Anuj) are captioned "calm half-lidded look" / "half-lidded eyes", i.e. the generator did not draw surprise either.
Generating a new reference would be an unreviewed canon image; not doing that here.

## Change (scripts/iterate.py, opt-in flag `--expr-detail`, default off = unchanged)
A fixed, pre-registered map from expression words to visible features, appended to the EDITOR prompt only (the
judge's check question stays the plain instruction):
- surprised → "Surprised means: eyes wide open with the whites visible all around the pupils, brow ridges raised
  high, mouth slightly open."
- smile → "A smile means: the corners of the mouth turned up, cheeks lifted, eyes relaxed."
Used by both routes (blend whole-panel edit and layer_edit v2), so the arms stay comparable.

## Runs (same starts, same seeds 101–104, independent, --restore, judge = LOOP_JUDGE)
- P3 and S2: "make the dragon look surprised", "make the panda smile" (smile = control: already 16/16 in v2).
- Arms: `layers-v3` (layer_edit v2 + detail) and `blend-v3` (blend + detail). Compared with the committed
  `layers-v2` and `blend` candidates of the same seeds (no detail).
- Blind sheets per scene and step mixing all four arms (16 candidates), new shuffle seed. Partial blinding: I have
  seen the old candidates. Labels claude-visual: surprised reads? canon kept? anything else changed / washed?
- Pass: detail arms ≥ no-detail arms on "surprised" in both routes, and no loss on "smile". Small n (4 per cell):
  reported per cell, not as a general claim.
- Codex verifies the diff before and the results after.

## Questions for the reviewer
1. Is appending feature text to the editor prompt only (judge question unchanged) the right split?
2. Is the smile control sufficient to catch over-steering (e.g. a cartoonish face that breaks canon)?

## Revision after Codex review (notes/codex-review-expression-detail.md: AGREE WITH CHANGES), adopted
1. Evidence restated from notes/figures/layers-phase3-v2-labels.jsonl (recounted): "surprised" layers v2 P3 1/4, S2 3/4
   (4/8) vs blend P3 4/4, S2 3/4 (7/8); smile 8/8 in both arms. Specific failure pattern: 2 P3 seeds give a
   non-surprised face. (Codex's split "P3 2/4, S2 2/4" does not match the file; the 4/8 total does.)
2. Scope: the detail text reaches the generic edit route (`Tools.edit` via `candidates()`) and `layer_edit`; the
   `face`/`redraw` route (direction words) is out of scope and untouched.
3. The no-detail comparison is a same-seed historical control (committed Phase 3 v2 / blend outputs, prompts in
   their loop.jsonl), not a paired randomized run.
4. Exploratory, per scene and route; no general claim. Pass rule kept but each cell reported with its counts.
5. Canon/style criteria for every surprised dragon candidate, fixed now, labelled blind: (a) reads as surprised
   (wide eyes + raised brow ridges); (b) dragon canon: horns, whiskers, adult proportions, no clothing; (c) same
   graphite style, no cartoonish exaggeration (no oversized eyes/mouth beyond the series' range, no new outline style);
   (d) nothing else changed / no wash. Good = all four.
