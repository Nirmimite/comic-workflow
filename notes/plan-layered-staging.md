# Plan: fix layered staging (desk, contact, scale), then route only rejected flat two-shots to layering

2026-12-27. Anuj: "do all of these" on "Staging fix: do you want me to plan it (desk and background geometry, contact,
scale) and switch production to layer only rejected flat images? That would need a new plan reviewed by Codex."
Written before any code change or run. Stack unchanged: FLUX.2 klein 4B q8, no LoRA; Qwen3-VL-8B judge, DINOv2-small.

## What failed (layered-blind, the author's notes on the layered images; `notes/figures/layered-blind-readout.md`)
| cell | note | cause in the route |
|---|---|---|
| e07 s7 | separate chairs facing each other, no shared desk; Dragon not looking at the laptop; both small in an empty room | the plate's desk is mid-depth behind them; each layer brings its own chair |
| e09 s7 | Panda stands on top of the desk; not pointing at the monitor; Dragon not at a desk | the plate's desk fills the bottom left, where Panda's box bottom is |
| e12 s42 | Panda's chair stands on top of the desk | the plate's desk spans the bottom; Panda's box bottom is on its top |
| e16 s42 | far apart, not back to back; Dragon much smaller than Panda | boxes fitted independently: no contact, no relative scale |
| e08 s7, s42 | Dragon's hand stops short of Panda's shoulder | align pushes each layer toward the other inside its box, but the boxes leave a gap |

The plate is generated without knowing where the characters go, so any furniture in it lands at a random place
relative to them. The fix takes furniture that characters use out of the plate and makes it a layer placed by box.

## Changes (all opt-in per panel; panels without the new keys compose exactly as now)
1. **Prop layers** (`props:` per panel: `{id: {text, box, z, align?}}`, box `[x0, y0, x1, y1]` fractions):
   - generated like character layers but text-only plus the bg-ref crop for style (`layers_phase1.py props4b`: prompt =
     prop text + GREEN + STYLE, refs `[bg_ref]`, layer seeds), chroma-matted with `layers.py matte --chroma`;
   - pick (first passing seed): matte has one main component covering 2-90% of the frame; strict judge count of the
     prop's own object >= 1; counts of person, panda, dragon == 0 (no character drawn into the prop);
   - composed in z order with the characters, fitted into its box by the same anchor rule (aspect kept, bottom on the
     box bottom, align);
   - the prop ids join the plate's duplicate-prop check, so a plate that also draws a desk is not chosen;
   - a panel whose prop has no passing seed is reported "not layerable" (flat shipped), like a character.
2. **Relative scale** (`height_ratio: {num, den, min, max}` on alpha heights after box fit): if num/den is outside
   [min, max], the layer that breaks it shrinks about its box bottom and align edge until the ratio is at the bound;
   layers only shrink (never leave their box). Logged as `fit.height_ratio`.
3. **Contact** (`contact: [a, b]`, optional `overlap_px`, default 8): after scale, a and b slide horizontally toward each
   other (half the distance each, see 3a) until, on the rows
   where both have alpha, min(left edge of the right layer - right edge of the left layer) = -overlap_px. Travel is
   capped at 0.25 W per layer; if the cap is reached or the layers share no rows, the panel composes without contact
   and logs `contact_failed` (the blind round shows it). Logged as `fit.contact` (shift px per layer).
   3a. Both layers move equally; a layer may stay put with `contact_fixed: [id]`.
4. **Specs** (`production/layered-staging.yaml`, the 6 failing cells; text, refs, seeds, character poses and boxes
   copied from `layered-apache-duo.yaml` unless listed):
   - e07 s7: plate without a desk; prop `desk` "a long plain wooden office desk seen from the front, with a plain
     laptop with a blank lid open on it" in front of both (z top), box across the lower third, so both read as seated
     at one desk; plate_require [] (was desk).
   - e09 s7: plate without a desk; prop `desk` "a plain wooden office desk seen from the front with a plain blank
     monitor on it" in front of Dragon (z: panda 1, dragon 2, desk 3), box over Dragon's lower half on the right;
     Panda's box bottom moves to the floor; plate_require [] (was desk, monitor).
   - e12 s42: plate without a desk (the scenario names no desk; Panda holds the laptop); plate_require [].
   - e16 s42: `contact: [panda, dragon]`, `height_ratio: {num: dragon, den: panda, min: 1.0, max: 1.3}` (both seated
     on the floor; canon: Dragon at least Panda's size).
   - e08 s7, s42: `contact: [dragon, panda]`, `contact_fixed: [panda]` (the hand reaches the shoulder; Panda's chair
     stays where it is).
   Character layers use the same pose text and layer seeds as layered-apache-duo, so they regenerate byte-identical
   (checked: chosen character layer sha256 must equal v1's, else the run stops for that panel).
5. **Run** (one model at a time, `run.py` telemetry): `make_layered.py production/layered-staging.yaml --out
   runs/layered-staging` (target, green, props, pick, plates, compose, check, sheet); targets must be byte-identical
   to v1's (`build_layered_blind.py --check-targets` style gate).
6. **Blind round `staging-blind`**: the 6 cells x (v1 layered, v2 layered) = 12 items, shuffled (RNG 20261228), same
   label page and checks. Claude labels blind first (claude-visual); Anuj reviews.
7. **Readout (pre-registered)**, per cell: v1 verdict, v2 verdict, v1 staging note resolved in v2 (the note's defect
   not named again and "matches the scenario" ticked), any canon check that passes on v1 and fails on v2 (regression).
   Totals: better / worse / equal; usable / fix / reject per arm; "matches the scenario" per arm. Success, stated
   before the run: v2 better on >= 4 of 6 and worse on none. e08 s7 and s42 share layers (5 independent draws).
8. **Production routing** (after the readout, whatever it shows, with the measured numbers):
   - two-shots go flat first (make_panel, unchanged); the pick sheet / review is the router: a flat two-shot rejected
     at review is redone on the layered route with an `anchor: bbox` spec;
   - `scripts/layered_spec_stub.py PANEL_SPEC --panel ID` writes a layered spec stub from a flat panel (text, refs,
     seeds, bbox -> anchor boxes, pose text from each bbox `desc`, plate text from the scenario's setting) for the
     author to edit; preflight validates it;
   - docs/GUIDE.md gets the rule and the measured rescue / control numbers, and that the route is not used for flats
     that pass (controls got worse: 2/3);
   - no automatic judge-based routing: the judge was not validated against the author's reject labels.
9. **Tests** (CPU, no model): synthetic RGBA layers for height_ratio (shrink only, bound reached, box kept) and contact
   (overlap reached, cap, no shared rows, contact_fixed); a panel without new keys composes byte-identical to before
   (re-compose v1's e11 s7 manifest inputs); stub writer round-trips through preflight.
10. **Not done here**: Context r4 (running separately, no desks or contact, unchanged route); any LoRA; any change to
    flat production.

## Risks
- Prop layers in green key may draw a floor shadow or a chair; the pick gate counts characters only. The pick sheet
  shows the chosen prop.
- A desk layer in front hides the characters' lower bodies; if the desk box is wrong the characters look cut. Boxes are
  chosen from the v1 composites before the run (scratchpad sheet) and recorded in the spec.
- Contact by mask overlap can make a hand overlap a head instead of a shoulder; the blind round judges it.

## Revision 1 (Codex r1 FAIL, 8 points; notes/codex-staging-plan.md in the paper repo). Supersedes items 1-9 above
where they differ.

**R1. Frozen inputs (point 6).** Each panel names `reuse_from: runs/layered-apache-duo/<cell>`. A new `reuse` step
copies the v1 target and control PNGs and, for each id in `reuse_layers`, the chosen v1 character source PNG and matte
(from v1 `pick.json`), and checks every sha256 against v1's pick/compose records; any mismatch stops that panel.
Reused characters skip green and pick. The only character layer drawn anew is e08's Dragon (R3); e08 s7 and s42 still
share it. The placed RGBA layers change wherever a transform changes (scale, contact); the source layers do not.

**R2. Geometry measured on v1 (scratchpad `staging-fails.png`; alpha > 127 on the placed v1 layers).**
- e08 s7: Dragon's claw (rightmost alpha, rows 0.25-0.40 of its height) is at canvas y ~ 440; Panda's shoulder (rows
  0.40-0.55 of his height) is at y ~ 615-715. No horizontal slide can put the claw on the shoulder.
- e16 s42: Panda alpha height 640 px, Dragon 542 px (ratio 0.85); torso rows 0.3-0.7: Panda's right edge 493-530,
  Dragon's left edge 586-620 (gap 56-127 px); Dragon's tail (rows 0.8-0.9) already reaches x 503.

**R3. Cells (points 1, 2).**
- **e07 s7:** Panda's layer owns the single laptop (on his lap, canvas y ~0.68-0.82). Plate text without a desk,
  `plate_forbid: [desk, table]`. Prop `desk`: "a long plain empty wooden office desk seen from the front, nothing on
  it", size 1024x384, z top, box [0.02, 0.80, 0.98, 1.15] (desk top at the laptop's bottom edge, so the laptop reads as
  on the desk; it covers both characters below y 0.80: legs, chair seats and bases; faces, paws and laptop stay
  visible). Prop forbid: laptop, monitor, chair, person, panda, dragon. Framing and Dragon's eyeline are unchanged
  (eval boxes kept, layers frozen): the blind round may still note "both small" and "Dragon not looking at the laptop".
- **e09 s7:** plate text without a desk, `plate_forbid: [desk, table, monitor]`, `plate_props: [floor]`; Panda keeps his
  box (bottom 0.90, now on the floor behind Dragon). Prop `desk`: "a plain wooden office desk in three-quarter view
  with one plain blank monitor standing on its left end, screen facing left", size 1024x640, z: panda 1, dragon 2, desk
  3, box [0.45, 0.60, 1.0, 1.10], align left (monitor end next to Panda's pointing paw at about (0.44, 0.73); Dragon's
  face at y 0.25-0.45 stays visible). Require desk 1, monitor 1; forbid chair, laptop, person, panda, dragon. Monitor
  position along the desk is not gated; the pick sheet shows it.
- **e12 s42:** plate text without a desk, ending "a wooden floor at the bottom", `plate_forbid: [desk, table]`; layers,
  boxes and Panda's laptop-on-lap pose unchanged.
- **e16 s42:** `height_ratio` then `contact` (R4).
- **e08 s7, s42 (declared exception):** a new Dragon layer, pose "Full body, three-quarter view facing right. Standing
  upright, one arm stretched forward and down at waist height, the clawed hand open and lowered as if resting on a
  seated friend's shoulder, kind expression", layer seeds 1-4, the usual pick gates; Panda reused. Then `contact` with
  bands (R4). If no seed passes, e08 is "not layerable" and counts as not better.

**R4. Rules (points 3, 4).** All measured on the placed, resized layer, alpha > 127.
- `height_ratio: {num, den, min, max}`: h = alpha bbox height of the whole silhouette (horns, tail, chair, carried
  props included). r = h_num / h_den. r < min: shrink den to h_num / min; r > max: shrink num to h_den * max. The shrunk
  layer is refitted by the anchor rule (bottom on box bottom, align edge kept). Validation: num != den, both are layers,
  0 < min <= max, finite. After the fix the achieved ratio is checked within 2 px of height; otherwise
  `height_ratio_failed` and the unshrunk placement is kept. Logged: heights before/after, scale factor. e16: num
  dragon, den panda, min 1.0, max 1.3.
- `contact: {left, right, left_rows, right_rows, overlap_px: 8, fixed: []}`: bands are fractions of each layer's own
  alpha bbox height (e16: both [0.30, 0.70], the torsos, so the tail and feet do not count; e08: Dragon claw [0.35,
  0.65], Panda shoulder [0.35, 0.55]). R = canvas rows in both bands where both layers have alpha. gap = min over R of
  (leftmost alpha x of `right`) - (rightmost alpha x of `left`). Shift s = gap + overlap_px; s <= 0 (already at or past
  the target): no move, logged. Otherwise `left` moves +ceil(s/2) and `right` -floor(s/2), or the non-fixed layer moves
  all of s. Fail (rollback to the pre-contact placement, log `contact_failed` with the reason): R empty; a layer
  would move more than 0.25 W; any alpha would leave the frame. After the move the achieved gap is checked to equal
  -overlap_px within 1 px. Integer pixels throughout.
- Order: box fit, height_ratio, contact, then props (props are placed by their boxes only).

**R5. Props and plates (point 5).** Prop spec: `{text, size, box, z, align, require: {object: count}, forbid: [...]}`.
Pick, per seed, on the prop matte rendered on neutral grey: (a) components of alpha > 127, 8-connected
(scipy.ndimage.label): the largest holds >= 90% of the alpha area (no detached blobs) and the alpha area is 2-90% of
the prop frame; (b) for each required object, strict judge count == the stated count; (c) for each forbidden object
(the listed ones plus every character id and every other layer's props), strict count == 0. A malformed count fails
the seed (fail closed). Plates: every object in `plate_forbid` plus each prop's required objects must count 0, strict;
malformed fails the plate; the existing duplicate-prop rule stays. Prop boxes may extend to y 1.25 (bottom off frame).

**R6. Legacy byte check (point 6).** Through the real entry point (`layers_phase1.py compose`) with frozen inputs, into
scratch directories: (a) v1 e11 s7 (anchor, no new keys) and (b) Context r2 p1 (head placement, no anchor). Each
composite PNG must equal the stored one byte for byte. Plus the CPU unit tests (item 9) with cases for a tail or chair
touching first, s <= 0, cap, frame exit, fixed layer, no shared rows, ratio below/above/unreachable, prop blobs,
desk without monitor, malformed counts.

**R7. Blind round and readout (point 7).** Labels as in the earlier rounds (Anuj's review mode since 2026-12-24: "i
suggest you label, i review and audit and finalize"; disclosed as not independent). Opaque ids, RNG 20261228; prior
exposure to v1 disclosed; the arm is guessable (new furniture). Per cell (all 6 in the denominator):
- **better** = strict rank gain (usable > fix > reject) AND the v1 staging defect resolved (v2 ticks "matches the
  scenario" and its note does not name the v1 defect) AND no canon check that passed on v1 fails on v2;
- **worse** = strict rank loss OR a new canon failure;
- **equal** otherwise; a missing v2 (not layerable) counts as not better.
Success, fixed now: better on >= 4 of 6 and worse on none. e08 s7/s42 reported together as well (5 distinct pairs).
These 6 cells are 3 rescues (e08 x2, e12) and 3 controls (e07, e09, e16): the round cannot give a production rescue rate.

**R8. Routing (point 8).** As item 8, plus: the stub keeps the panel's effective seed, size and refs, records the
rejected flat's path, seed and sha256, and writes `TODO` for any missing box, pose, setting or support (preflight refuses
a spec with TODO). The GUIDE says a rejected flat is eligible for a layered retry, the layered composite needs its own
review and sign-off to ship, and a failed retry leaves the flat rejected. It states both control comparisons (2/3 worse
against the same-round flat verdicts, 3/3 against the prod-blind verdicts) and that adopting the route for passing flats
is not supported by the data.

## Revision 2 (Codex r2 FAIL; notes/codex-staging-plan-r2.md). Supersedes Revision 1 where they differ.

**S1. Baseline pinned before the run (r2 point 6).** `scripts/pin_staging_baseline.py` writes
`notes/figures/layered-staging-baseline.json`, committed before any generation: for each of the 6 cells, the sha256 of
the v1 target and control PNGs, each chosen character source PNG and matte (paths from v1 `pick.json`), the chosen
plate and the v1 composite. The `reuse` step copies those files and checks them against this file.

**S2. Legacy byte check without new model answers (r2 point 6).** `judge.py` gets a `ReplayJudge` (selected with
`LAYERS_JUDGE_REPLAY=<log.jsonl>`): `locate` and `count` return the answers recorded in that run's log for the same
image path and question, and raise if none is recorded. Fixtures (a) v1 e11 s7 and (b) Context r2 p1 compose through
`layers_phase1.py compose` with replayed answers into scratch directories; the composites must equal the stored ones
byte for byte. No model loads in this test.

**S3. Contact on marked features (r2 point 3).** Bands are rounded outward: rows floor(y0 + f0*h) to ceil(y0 + f1*h)
of the placed layer's alpha bbox (y0, h). Per side, a `feature`:
- `edge` (default): the facing edge over the whole band (e16 backs: both bands [0.30, 0.60], measured to exclude the
  Dragon's haunch and tail, which reach x 492 below 0.60);
- `tip`: the single row in the band where the layer reaches furthest toward the partner (e08 Dragon claw, band [0.35,
  0.70]); the contact rows are that row +/- 20 px.
R = contact rows of one side that lie in the other side's band and where both layers have alpha. e08 Panda shoulder
band [0.35, 0.55] (canvas y 612-714 on the reused layer). If R is empty, `contact_failed` (no row of the claw is level
with the shoulder): the panel composes without contact and the cell fails its staging question. After moving, the
achieved gap is recomputed; if it is not -overlap_px within 1 px, the move is rolled back and `contact_failed` is
logged. e08 pose wording avoids preflight's support words: "one arm stretched forward and down, the clawed hand open
and lowered to a seated friend's shoulder height".

**S4. Placed checks, diagnostic and shown on the pick sheet (r2 points 1, 2).** e07: placed desk alpha top within
[0.78, 0.84] H (the laptop's lower edge is ~0.82). e09: placed desk+monitor alpha top <= 0.70 H and left <= 0.50 W
(near the paw at ~(0.44, 0.73)); prop size 1024x768, box [0.45, 0.56, 1.0, 1.12]. e09 and e12 plates: `plate_require:
[floor]` (strict count >= 1), so the selected plate shows a floor. Failing these does not stop the run; the readout
reports them.

**S5. One object set for every layer and the plate (r2 point 5).** make_layered computes, per panel and once: the
objects each layer owns (character props + prop `require`), and writes them to scene.yaml. Every other layer (reused
ones included, checked at the reuse step on their grey renderings) and the plate must count each owned object 0,
strict, fail closed; plate_forbid adds to the plate's list. The plate judge and the plate selector read the same list.
Test: an e09-style character matte containing a monitor is refused when the desk prop also owns a monitor.

**S6. Scale manifest (r2 point 4).** The 2 px check is |placed alpha height - target height| <= 2. The manifest keeps
the final scale and x, y, so the existing exact-recompose check covers adjusted placements.

**S7. Staging questions and scoring (r2 point 7).** Each cell's two items get extra checks on the label page, the
same for both arms, so they do not reveal the arm:
- e07: "both seated at one shared desk";
- e09: "Panda standing on the floor behind Dragon", "Panda pointing at the monitor";
- e12: "Panda's chair on the floor, not on a desk";
- e16: "sitting back to back, touching", "Dragon about Panda's size or larger";
- e08 s7, s42: "Dragon's hand on Panda's shoulder".
Resolved = every staging check of the cell ticked on v2. **better** = rank gain (all 6 v1 verdicts are fix, so v2
usable) AND resolved AND no canon check that passed on v1 fails on v2. **worse** = rank loss OR a new canon failure OR
v2 missing (not layerable). **equal** otherwise. e07's framing and Dragon's eyeline are known, unaddressed defects;
they do not block "better" if the cell's staging check and rank gain hold, and are reported. Success: better >= 4 of
6 and worse 0.

**S8. What the result decides (r2 point 8).** Success: the new keys (props, height_ratio, contact) are documented as
supported for layered retries, with the numbers. Failure: they stay experimental, no production spec uses them, and
the GUIDE documents only the existing layered route as a manually reviewed retry for rejected flats. Either way the
flat route stays the default and the retry needs its own sign-off.

## Revision 3 (Codex r3 FAIL; notes/codex-staging-plan-r3.md). Supersedes Revision 2 where they differ.

**T1. e07 placed checks (r3 point 1).** Before the run, the reused Panda layer's laptop is measured once and recorded in
the baseline file: its lower edge row per column over its x span (alpha > 127 in a hand-set laptop box on the v1 placed
layer, recorded with the box). After compose: over the laptop's x span the desk's top alpha row is within 4 px of the
laptop's lower edge in every column (meets the laptop across its width), and no desk alpha lies above the laptop's
lower edge in the laptop's span (paws and keys, which sit above it, stay visible). Diagnostic, reported.

**T2. e09 (r3 point 2).** Extra staging check "Dragon seated at the desk". The placed-bounds diagnostic is computed on
the actual matte alpha after the fit (no aspect assumption). The monitor's position is judged by the blind round's
"Panda pointing at the monitor".

**T3. e08 pose and tip (r3 point 3).** Pose: "Full body, three-quarter view facing right. Standing upright, one arm
stretched forward and down, the clawed hand open and lowered to the shoulder height of a friend in a chair in front of
him, kind expression" (no SUPPORT_RE word; preflight is run on the spec before anything else). Tip: the rows in the band
whose extreme is within 2 px of the furthest are tied; the tip row is their median (lower row on an even count). The
pick sheet shows the tip row on the chosen layer; that the extreme is the claw is checked there, not automatically.

**T4. Scale raster (r3 point 4).** Heights are measured on the raster produced by the same resize call that compose
uses (LANCZOS to int(w*scale), int(h*scale)), so the checked height is the composed one.

**T5. Shared objects (r3 point 5).** An object may appear on every layer that declares it (e07: both character layers
declare a chair) and must count 0 on every layer that does not and on the plate. Tests: the stray-monitor case is
refused; two declared chairs pass.

**T6. Replay (r3 point 6).** ReplayJudge keys answers by (sha256 of the image bytes, method, question), built from the
fixture run's log, where each logged image path is hashed from the fixture's files. Grey renders are recreated
byte-identically, so their hashes match. A missing entry raises `ReplayMissing`, which compose re-raises even in anchor
mode. Fixtures run with their original options (`--tone bg` for v1 e11 s7; Context r2 p1 with the options recorded in
its log). v2's plates directory holds only plates generated for v2.

**T7. Scoring baseline (r3 point 7).** Rank and canon comparisons use this round's labels of both arms (the fresh v1
labels), not the historical ones. The staging checks are stored with the item's checks but scored separately from the
canon checks; the scorer reports all 6 cells, a missing v2 as worse. Tests (scratch server, scratch labels): per-item
staging checks save and reload; the scorer handles a missing v2.

## Revision 4 (Codex r4 FAIL on two points; notes/codex-staging-plan-r4.md)
- **U1 (point 1).** e07 gets a third staging check, "both characters' paws visible", on both arms' items, so the blind
  round checks the paws outside the laptop's span (Dragon's paws on his knees). T1's span check stays as a diagnostic.
- **U2 (point 6).** `free()` returns at once when `LAYERS_JUDGE_REPLAY` is set (both calls in compose go through it),
  so the replay byte checks run without importing MLX.
- **Nits (r5 PASS WITH NITS).** e07's staging checks, in full: "both seated at one shared desk", "both characters' paws
  visible". Replay scratch directories live under the repo root (`runs/scratch-replay/`), because compose writes paths
  relative to it. Codex plan review: r1-r4 FAIL, r5 PASS WITH NITS.

## Clarification before implementation (2026-12-27, no run yet)
- T1, measured on the v1 e07 composite (scratchpad `e07-laptop.png`): the laptop base is slanted, lowest at canvas
  y ~845 (x ~200-300) and rising to ~760 at its right end (x ~490), with Panda's legs directly below it, so a
  per-column "lower edge" cannot be separated from the body and a level desk cannot meet a slanted base in every
  column. The e07 desk box top is therefore set to the base's lowest point, y 845 (box [0.02, 0.825, 0.98, 1.17]),
  and the T1 diagnostic becomes: over x 200-490, the desk's top alpha row is within 4 px of 845 and no desk alpha lies
  above y 841. Recorded in the baseline file.

## Implementation notes (before the run)
- Legacy byte check fixture (b) is `runs/layers/prod/validate/s7-handover` (head placement, fit_bottom) instead of
  Context r2 p1, whose plate files are no longer on disk; both fixtures compose byte-identical
  (`tests/test_compose_replay.py`).
- Added during the code review (Codex r1-r8 FAIL, r9 PASS): the plate's strict list includes every character prop; a
  character seed whose layer draws a forbidden object is skipped and the next seed tried; e08-s42 copies e08-s7's new
  Dragon layer (`share_layers`, sha256-checked); a prop seed must stay visible (>= 5% of H, on the composed raster)
  when fitted into its box; resumes are bound to the pick (spec, scene, chosen layer and plate hashes), and generation
  refuses a panel directory that already has a pick.
