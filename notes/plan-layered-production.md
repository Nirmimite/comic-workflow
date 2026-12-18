# Plan: layered panels as the production output (for Codex review, 2026-12-18)

Anuj: "go" on step 2 ("make make_panel.py output a layered panel by default"). Today only P3 and S2 have layers; each
was built by hand: a FLUX 3 target, per-character green-key layers (4B + A5 + refs, pose text written to match the
target, seed picked by eye), FLUX 3 plates, then `layers_phase1.py compose` (head-matched, fit_bottom, background tone).
Evidence for doing it: layer moves 9/9 vs blend 0/36, removals 4/4 vs 5/16, exact (notes/figures/layers.md).

## Change: `scripts/make_layered.py SPEC.yaml --out D` (make_panel.py unchanged; opt-in, one model at a time)
Panel spec = the make_panel two-shot/single spec plus, per character, `pose:` (the pose/expression text used for its
green layer) and a panel-level `plate:` (the scene without characters) and `props:` per character (props that belong
in that character's layer, e.g. chair). Steps, every one logged in D/layered.jsonl and wrapped in run.py:
1. **Target**: the existing make_panel route (FLUX 3 + refs + bbox for two-shots; 4B + A5 + refs for singles), 1 seed
   per panel (seed from the spec).
2. **Green layers**: 4B + A5 + the character's refs, pose text + the Phase-0 green-key suffix, 4 seeds →
   `layers.chroma_matte`. Automatic pick, pre-registered, lowest seed that passes all of:
   a. matte: one dominant alpha component ≥ 95% of alpha area; no green residue (despilled px with G−max(R,B) > 20
      inside alpha < 0.5%); alpha bbox not touching the left/right/top edge;
   b. identity: DINO margin vs the character's refs ≥ the 10th percentile of the published crops (eval/score.py);
   c. pose: the judge's head box aspect within ±35% of the target's head box for that character and same facing
      (judge yes/no "is the <char> facing left/right", asked on target and layer; must agree).
   No seed passes → the panel is reported "not layerable" and keeps the flat target (no silent fallback).
3. **Plate**: FLUX 3, the `plate:` text + the P3/S2 no-characters suffix, background crop of the target as reference
   (spec `bg_ref_box`, default: the box above both heads), 2 seeds. Pick: lowest seed with no duplicated layer props
   (judge count, as compose does) and plate tone gamma (background-only) inside the logged guard; if none, lowest seed
   with no duplicates (guard stays diagnostic, as decided in the tone-guard result).
4. **Compose**: `layers_phase1.cmd_compose` logic (head-matched placement, fit_bottom when the target figure runs off
   the frame, z from the spec, background-only plate tone), refactored into a function that takes the scene config
   instead of module constants. P3/S2 constants become two scene configs; regression: recomposing P3 and S2 must give
   byte-identical `__none.png` and manifests to the committed ones.
5. Output per panel: `D/<id>.png` (the composite), `D/<id>__layers.json` (iterate.py `--layers`, `--move-method auto`),
   the flat target, and a pick log. The composite recomposes exactly from the manifest (check_layer_exact).

## Validation (new scenes, not P3/S2)
- 3 new panels written now, before any run: two two-shots with different layouts (S3: panda left seated at a desk,
  dragon right standing holding a mug, no touching; S4: dragon left leaning on a bookshelf, panda right sitting on a
  bean bag with a laptop) and one single (S5: dragon at a window, three-quarter right, mug).
- Blind sheet per panel: layered composite vs the flat target vs one more flat seed (control). Labels (mine, claude-
  visual; Anuj's if he gives them): coherent (reads as one drawing), on canon, no pasted look. Gate: layered coherent
  on ≥ 2/3 panels and every picked layer passes canon by eye.
- Loop check on each layered panel: `iterate.py --move-method auto` with one move + one removal (two-shots) or one
  move + one resize (single); exactness 0 and held for review.
- Telemetry: every step via run.py (Trackio project dpvd-loop, group layers-prod), pick reasons in layered.jsonl.

## Not in this step
Contact shadows, gestures that follow a move, editing the comic repo (Stage 4 hookup), the 007 blind A/B (separate).

## Questions for the reviewer
1. Are the automatic layer-pick rules (a–c) sound and fail-closed, or is pose matching too weak?
2. Is the compose refactor + byte-identical P3/S2 regression enough to trust the shared code?
3. Is 3 panels with a coherence gate of 2/3 a meaningful validation, given my labels are the only ones?

## Revision after Codex review (notes/codex-review-layered-production.md: AGREE WITH CHANGES), adopted
1. Scope: a new opt-in orchestrator `scripts/make_layered.py`; make_panel.py and layers_phase1.py stay unchanged and
   are called as subprocesses (each its own process → one model in memory at a time): make_panel.py for the target
   (+1 control seed) and the green layers, `layers.py matte --chroma`, and `layers_phase1.py flux3/compose/sheet
   --scene <generated YAML> --tone bg` for plates and compose. No compose refactor, so P3/S2 code paths are untouched.
2. Pick metrics are NEW code in make_layered.py, logged per seed:
   a. matte: alpha>0.5 connected components (cv2, 8-conn); dominant component ≥ 95% of alpha area; no foreground =
      fail; residual green inside alpha (Lab 128−a* > 6 where alpha > 0.5) < 0.5% of alpha px; alpha bbox must not
      touch the left/right/top edge (bottom allowed: fit_bottom figures run off the frame).
   b. identity: `eval/score.id_scores` margin on the layer flattened on paper ≥ the 10th percentile of the same
      margin over that character's cleaned published crops (data/crops_clean/<char>/), computed once and logged.
   c. facing: judge (LOOP_JUDGE) yes/no "Is the <char> facing toward the left side of the image?" on the target
      crop of that character and on the layer; must agree. Pose/expression/props are NOT auto-checked: the pick sheet
      shows target crop vs picked layer and stays a human-reviewed gate (recorded as not reviewed until Anuj looks).
   Any error, missing detection or missing metric fails the seed. No seed passes → panel "not layerable", flat
   target kept, reported.
3. Plates: pick = lowest seed whose judge prop counts show no duplicated layer props. The tone guard is diagnostic
   only (logged, not a gate). Judge error → seed fails.
4. Manifest contract: compose already writes both `rgba` (placed) and `layer` (source path) per layer;
   `iterate.recompose` reads `layer`, and P3/S2 manifests recompose to their composites with max diff 0 (loop-route
   dry checks, 2026-12-17). Every emitted manifest is recomposed and must equal its composite (max diff 0).
5. Edge coverage in the 3 new panels: a bottom-reaching seated figure with its chair in the layer (S3 panda, S4
   dragon), z overlap allowed in S4, a single 1024×1024 panel (S5, non-default canvas). Loop check per panel:
   the start manifest recomposes exactly (iterate's own start check), a layer move and a removal/resize are held for
   review, and a blend edit followed by a move falls back to blend (S3 only).
6. Calibration before GPU: run the pick rules on the 16 already-labelled P3/S2 green seeds (all labelled usable);
   any rejection there is a false reject to fix before the new runs.
7. The 3 panels are a feasibility screen, reported per panel; no production-quality claim. Criteria fixed now:
   coherent = reads as one drawing (no pasted look, tone consistent, figures sit on the floor/chair); canon kept;
   compared blind against the flat target and a flat control seed. Anuj's labels requested.

## Calibration result (before any new panel; runs/layers/prod/calibrate, calibrate-v2)
- Rules v1 rejected all 16 labelled-usable P3/S2 green seeds: residue counted soft edges (0.5–1.9%), full figures
  score below the close-up published crops (S2 panda margin 0.15–0.19 vs p10 0.28), and the judge called the
  right-facing S2 dragon left-facing (3/4 S2 dragon seeds "disagree").
- Rules v2: residue in the figure's interior (alpha eroded 7 px; max 0.27% on the 16), identity margin > 0 (own vs
  other character), facing by DINO (layer vs its mirror against the target crop; 16/16 correct). v2 passes 15/16 and
  picks seed 1 for all four characters (= my by-eye picks). The one reject (P3 dragon s3) touches the top edge: its
  horn tips are cut off; my Phase-0 label had missed that. Calibrated on positives only: false accepts untested.
- Test panels written: production/layered-screen.yaml (S3 two-shot, S4 two-shot with z overlap allowed, S5 single at
  1024×1024), loop and chain instructions included.

## Diff review (notes/codex-review-layered-production-diff.md: DISAGREE) → fixes
Adopted: per-panel fail-closed (exceptions → panel_failed, others continue, status.json, exit 3 if any panel is not
layered); plate pick requires an int judge count for every layer prop + person/panda/dragon (missing/malformed =
plate fails), no plate → panel fails; output files checked; docstring now says 15/16; unused p10 code removed;
preflight (fields, refs exist, bbox order/range, layers = chars). Not adopted, with evidence: (6) compose manifests do
carry `layer` (the source path) besides `rgba`; P3's manifest has it for every layer and recomposes to max diff 0;
(7) the bboxes follow [top, left, bottom, right] on 0–1000: S3 panda [300, 60, 1000, 440] = left side, same
convention as the committed S2 dragon box [250, 40, 1000, 450]; (4) load_scene's size is [w, h] like make_panel's.

## Result (screen v1, 2026-12-18; runs/layers/prod/screen, labels notes/figures/layers-prod-screen-labels.jsonl)
- Layered: S3 yes, S5 yes, S4 no (all 4 dragon seeds fail interior residue 0.55–0.84% vs 0.5%: scattered
  green-tinted shading pixels inside the grey figure, not visible as green at sheet size; the limit was set on 16
  positives and is not loosened after seeing this test). Every emitted manifest recomposes exactly (max diff 0).
- Blind sheets (mine, labelled before the key): all 8 tiles coherent. Canon: S3 layered composites both show an Apple
  logo on the laptop (the picked panda layer, seed 1; seeds 3–4 have none: the pick rules do not look for logos);
  S5 layered dragon (seed 2) squat, borderline proportions. Flat targets and controls on canon (4/4).
- Gate: coherent ≥ 2/3 panels met (2 layered, both coherent); "every picked layer passes canon by eye" NOT MET (S3
  panda layer off canon: logo; S5 dragon layer undecided, labelled canon: null, borderline proportions; Codex
  results check: notes/codex-review-layered-production-results.md, corrected wording). Feasibility: the mechanics work; the automatic pick is not a canon check.
- Loop checks: S3 move/remove/resize: layer ops, removal held, all exact (0). S5 first ran the whole-panel outpaint
  while logging "layers" (bug: single-character panels skipped the layer branch); fixed in iterate.py (Codex OK,
  notes/codex-review-layers-single-move.md), rerun: move + resize are layer moves, held, exact 0
  (S5/loop; the buggy run kept as S5/loop-v1-singlebug). S3 chain: smile (blend) then move → blend fallback, held.
- Post-hoc fix tried (labelled as such, not the pre-registered screen): S3 + S4 panda pose text now asks for a plain
  laptop with a blank lid; S3 rerun into runs/layers/prod/screen-v2.
- Screen v2 (S3 only, post-hoc pose fix): layered, picks panda s1 + dragon s2, plate s1, all manifests exact (0).
  The Apple logo is gone from all 4 panda seeds; the picked seed keeps a faint plain round mark on the lid (minor).
  Composites coherent. Not blind (I knew the v1 layout). The general gap stays: the pick has no logo/prop canon check,
  so pose text has to rule logos out, and a human looks at the pick sheet.
