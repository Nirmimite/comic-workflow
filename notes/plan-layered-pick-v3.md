# Plan: pick rules v3 (2026-12-18; Anuj: "go ahead" on the 4 proposals in notes/plan-layered-pick-validation.md)

## Evidence gathered before writing this (offline, no generation)
- Green residue: the despilled layers (what is composited) have 0 visible-green interior pixels (Lab 128−a* > 6,
  alpha eroded 7 px) on all 68 green seeds (calibration 16, screen v1 28 incl. S3, screen-v2 4... listed in the
  calibration log). No seed has any strongly green original pixel (128−a* > 20) inside the figure. The largest
  green-tinted connected blobs (up to 888 px) are semi-transparent steam and drawn floor shadows, which render
  correctly on paper (crops checked). So the residue gate measures spill that despill removes; it rejected 16/28
  dragon seeds and made S4 and S11 not layerable without a visible defect.
- Facing: DINO margin m = sim(layer, target crop) − sim(mirror(layer), target crop). S6 panda: −0.035, −0.034,
  −0.032, +0.002 (all 4 face the wrong way; s4 slipped through). Symmetric views (front S10, back S11) have small
  positive margins (0.001–0.03), so a fixed margin threshold would reject them.

## Rules v3 (proposals 1–4)
1. Facing (fix, not just reject): per character, the median margin over its seeds decides orientation: median < 0 →
   every layer of that character is mirrored (written as `<layer>__mirror.png`, used for every later check and the
   scene). A seed then fails only if its own margin, after the flip, is < −0.01 (it disagrees with the others).
   Mirroring is safe for these characters (no text or one-sided markings in canon; the A5 data includes mirrored
   crops? — to check: if not, the pick sheet stays the human gate for it).
2. Canon on the layer (new, judge LOOP_JUDGE yes/no on the layer on paper, fail closed on judge error):
   panda: "Is the panda wearing glasses?" must be yes; both: "Is there a logo, brand symbol or any text visible?"
   must be no; dragon: "Does the dragon have wings?" no, "Is the dragon wearing clothing?" no.
   Calibrated BEFORE use on the labelled seeds (36 validation + S3 v1 panda logo seeds 1–2 vs 3–4 + 16 P3/S2):
   a question becomes a gate only if it raises no false alarm on labelled-good seeds and catches its known
   negatives (S11 panda s1 spectacles; S3 v1 panda s1–s2 logo); otherwise it stays logged as diagnostic.
3. Green residue: demoted to diagnostic (logged); replaced by a gate on what is composited: visible green in the
   despilled layer's interior < 0.1% (it is 0 on every seed so far; catches a future despill failure).
4. Props the pose rests on: preflight requires a `support:` key for any layer whose pose text says lean / leaning /
   sit / sitting / seated / resting, naming the surface, and the surface must appear in that layer's `props` or in
   the `plate` text. (S9's target invented a table neither had.)
Unchanged: dominant component ≥ 95%, left/right/top edge, identity margin > 0. Cut-off torso (S10 s2) has no rule:
the pick sheet stays a required human check, and the report says so.

## Validation
- Recompute v3 on all labelled seeds offline (no generation): report the 2×2 vs my labels, and the change vs v2.
  These labels were used to design v3, so this is a fit, not a test.
- Test on 4 fresh panels written before any run (not S3–S11), same protocol as the validation run: labels from
  the neutral sheet before the pick, then pick/compose/check/sheet + loop checks. Include one dragon-heavy panel
  (residue case), one pose that leans on a support, one mirrored-facing risk, one with a device.

## Revision after Codex (notes/codex-review-layered-pick-v3.md: AGREE WITH CHANGES), adopted
1. Mirror = a real RGBA file `<layer stem>__mirror.png` next to the layer (and its on-paper copy); pick.json, scene
   and therefore compose + manifest `layer` paths point to it. Compose already locates the head on the layer image
   itself (layers_phase1 line ~187), so placement is computed from the mirrored file. Exactness check unchanged.
2. Orientation rule, decisive or fail closed: per character, n_neg = seeds with m < −0.01, n_pos = seeds with
   m > +0.01. Flip all iff n_neg ≥ 3 and n_pos = 0. Otherwise no flip, and a seed with m < −0.01 fails. Any picked
   layer that was flipped is flagged `needs_review` in pick.json and marked MIRRORED on the pick sheet.
3. Judge questions: strict parse (answer starts with "yes" / "no", anything else = fail closed). Each question has a
   fixed expected answer and is calibrated separately; it becomes a gate only if it has 0 false alarms on labelled-
   good seeds AND catches every known negative for it; known negatives are few (spectacles 1, logo 2, wings/clothing
   0), so wings/clothing can only stay diagnostic, and any gate is reported with its n.
4. Visible-green gate: measured on the composited RGBA layer's RGB (not the keyed source), alpha > 127 eroded 7 px,
   share of pixels with Lab 128−a* > 6 < 0.1%. (My earlier measurement used exactly this; Codex's shell could not
   run the heredoc, so it is re-checked by the calibration run below, logged per seed.)
5. Support: explicit `support:` key required when the pose text matches lean|leaning|sit|sitting|seated|resting|
   rest(s) on|kneel|perch; its value must be in that layer's `props` or in a new structured `plate_props:` list.
   Visual check that the support appears stays human.
6. v3 recomputed on labelled seeds = fit only; the frozen v3 is tested on 4 fresh panels; the pick sheet stays a
   mandatory human check (passing automation ≠ usable/canon).

## Canon question calibration (runs/layers/prod/canon-calibration.jsonl, LOOP_JUDGE, 280 answers, 0 malformed)
- glasses (expect yes): caught the 1 known negative (S11 panda s1), 0 false alarms on 55 others → GATE (n_neg = 1).
- logo (expect no): caught both known negatives (S3 v1 panda s1, s2) and flagged 6 more answers on 4 images; all 4
  checked by eye: 3 really have an Apple logo (P3 panda s3, which my Phase-0 label had called usable; S4 panda s2
  and s4, unlabelled), 1 borderline (S3 v2 s1 faint round mark). 0 clear false alarms on 104 → GATE (n_neg = 5).
- wings, clothing (expect no): 56/56 "no", no negatives exist → diagnostic only.

## v3 refit on the labelled seeds (fit, not a test; runs/layers/prod/refit-v3, run.py lp-refit-v3-*)
Validation panels, 36 seeds vs my labels (raw script output: TA 22, FA 10, TR 1, FR 2, uncertain-pass 1). Of the
10 "false accepts": 4 are the S6 pandas, which v3 mirrored (orientation n_neg 3, n_pos 0 → flip); my labels were
for the unmirrored layers ("faces the wrong way"); the mirrored files face and point right like the target
(relabelled, variant: mirror) → true accepts. 1 is S10 s1 (my measured label error). Remaining false accepts: 5 =
S10 s2 (cut-off torso) and all 4 S11 dragons (head turned in the target, back of the head in the layers): v3 made
S11 layerable by dropping the residue gate, and nothing checks head pose. False rejects 2: horn tips at the top
edge (S6 d3, S7 d3). True reject 1: S11 panda s1 (glasses gate).
With the S6 mirror relabels: TA 26, FA 6, FR 2, TR 1 (+1 uncertain pass); with the S10 s1 correction too (now a
label row that supersedes the pre-pick one): TA 27, FA 5, FR 2, TR 1. Picked layers: S6 (mirrored panda s1, dragon
s1), S7, S8, S9, S10 usable; S11: v3 accepts it as layerable and picks dragon s1, which is a FALSE ACCEPT (head
pose), so the S11 layered panel would be wrong. (Codex fit check: notes/codex-review-layered-pick-v3-fit.md.) Screen panels: S3 now picks panda s3 (no logo,
v2 picked s1 with a logo); S4 becomes layerable (dragon s1, panda s1; unlabelled → needs a look); S5 picks
dragon s1 (v2: s2, the squat one).
What v3 still cannot see: head/pose details, cut-off torsos, horn tips at the edge vs a real cut → pick sheet stays
mandatory.

## Fresh test of frozen v3 (S12–S15, specs 08ab742, labels 65c6030 before the pick; runs/layers/prod/test-v3)
| 24 seeds | pick pass | pick fail |
|---|---|---|
| labelled usable (20) | 19 | 1 (S12 dragon s1: identity margin −0.048) |
| labelled unusable (4) | 3 (S14 dragon s2–s4) | 1 (S14 dragon s1, by the top-edge rule, not for its gesture) |
- All 4 panels layerable; 12/12 emitted manifests recompose exactly. Picked layers: S12, S13, S15 usable; S14 picked
  dragon s2 = false accept: every S14 dragon raises a claw upward while the target points at the phone (a gesture
  mismatch no rule measures). Composites (mine, not blind): all 4 read as one drawing.
- Not exercised by this test: the facing flip (no character had n_neg ≥ 3), and the glasses/logo gates had no
  negatives to catch (0 false alarms on 12 panda + 12 dragon seeds).
- Loop checks: every candidate a layer op, exact (all exactness 0); judge-accepted and needs_review: S12 move, S13 move +
  resize, S15 move + resize; S12 and S14 removals held by the layer-removal rule (the judge does not score
  removals); the judge rejected the S14 dragon move (give_up).
Conclusion (the v2 comparison comes from the S3–S11 refit, not this test): v3 removes the v2 false rejects that
made panels not layerable and catches logos and missing spectacles;
what remains are pose/gesture/head mismatches and cut-off torsos, which only the human pick sheet catches.
(Codex results check: notes/codex-review-layered-pick-v3-test.md; its 2 wording corrections applied.)
