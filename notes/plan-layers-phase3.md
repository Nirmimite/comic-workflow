# Plan: layered panels Phase 3, layer-local removals and expressions (for Codex review, 2026-12-17)

Anuj: "run next steps". Step 1 (plate tone) is done (notes/figures/layers.md "Plate tone guard"). Contact shadows are
dropped for now: in both scenes every figure runs off the frame bottom or sits behind the desk, so there is no
visible ground contact to shade, and the test could not discriminate. Gesture adaptation is the same mechanism as an
expression edit (an edit of one layer), so it rides here as one exploratory instruction.

## Question
Phase 2 showed that moves on layers beat blend 9/9 vs 0/36. Do the other loop operations also win on layers?
- **Removal** ("remove the panda"): drop the layer, recomposite. Deterministic, no model call.
- **Expression** ("make the panda smile"): edit only that character's layer, restrict the change to its head, re-matte,
  recomposite. The rest of the panel cannot change.
- **Gesture** (exploratory, S2 only): same as expression but the change is allowed anywhere in that layer.

## Method (scripts/iterate.py, `--move-method layers` only; other methods unchanged)
New `Tools.layer_edit(src, who, instr, kind, seed, out)`, called from `candidates()` when move_method == "layers" and
the step is a removal of a character, an expression edit (EXPR words + a named character) or a gesture
(point/raise/wave/hand/arm + a named character). Anything else falls through to the existing paths.
1. **remove**: recomposite the manifest's layers in z order without `who`, over the toned plate (same code as
   layer_move). Props baked into the layer (P3 panda: chair + laptop; dragon: chair) leave with it. That is a known
   consequence of the layer design and is labelled separately ("prop gone with the character: acceptable?").
2. **expression / gesture**: the layer's source is the green-key generation (`<mattes>/../<name>.png`, asserted to
   exist). One 4B + A5 edit of that image (4 steps, q8, its own size), prompt: `{instr}. Keep {NAME}'s identity, pose,
   body, outfit, size and position exactly unchanged. Keep the plain flat green background. Same graphite pencil and
   ink style. No text.` Then `tone_to` back to the source image, `layers.chroma_matte` → edited RGBA layer.
   Region in LAYER pixels: expression = the layer's judge head box (`layer_head` in the manifest, made by LOOP_JUDGE
   in Phase 1 compose) + 0.03; gesture = whole layer. The new layer = original layer outside the region, edited layer
   inside, feathered (σ = 0.015 · layer size), on RGB and alpha both. Placed with the manifest's scale/x/y, then
   recomposited.
3. **Restore region**: the bbox of pixels where the candidate differs from the start composite, plus 4σ of restore's
   feather, goes into `seam_region` (as layer_move does). So `--restore` is a no-op on layer candidates and the
   other_change guard sees the true change area.
4. **No-op flag** (pre-registered): mean |ΔL| inside the region between the original and the edited layer < 2.0 (Lab L,
   alpha-weighted) → `noop: true` in the tone log. Labels will test it.
5. Logged per candidate: kind, region, edit seconds, tone gamma, matte stats, the no-op metric, changed-pixel bbox.

## Runs (same starts as Phase 2, so the blend arm is comparable and plate tone is not a confound)
- P3 start: `runs/layers/phase1/compose/plate-flux3__s1__none.png` (+ its `__layers.json`).
- S2 start: `runs/layers/s2/compose/plate-flux3__s1__none.png` (identical to compose-tg; tie in the tone step).
- Instructions (one round, `--independent --restore`, like Phase 2):
  - both scenes: "remove the panda", "remove the dragon", "make the panda smile", "make the dragon look surprised";
  - S2 only (exploratory): "make the panda point up at the screen".
- Arms: `layers` (removal 1 candidate: deterministic; edits 4 candidates, seeds 101–104) vs `blend` (current loop:
  whole-panel 4B edit + restore to the object box / head box; 4 candidates). Judge = LOOP_JUDGE, unchanged.
- Each run wrapped in scripts/run.py (`--project dpvd-loop --group layers`), one model in memory at a time, sequential.

## Labels and gates
- Blind per-step sheets (`scripts/blind_steps.py`: START + all candidates of both arms, shuffled, plus a zoom sheet).
  Labelled by me (claude-visual) before opening the key. Per candidate: instruction done? identity and canon kept?
  anything else changed? seam / halo / matte edge? For removals: hole filled plausibly (plate shows through)? prop
  gone with the character acceptable? For the layers arm the start is the layered composite, so Phase 1's coherence
  caveat still applies.
- Exactness check (extended `check_layer_exact.py`): every layers candidate equals the recomposite of its placed
  layers; for expressions, max |Δ| = 0 outside the logged region (placed head box + feather).
- Reported: good counts per arm and kind; judge pass vs my labels; whether the no-op flag matches the labels.
- Gate for "layers route for removal/expression in the loop": layers good ≥ blend good on each kind, with 0 pixels
  changed outside the region. Gesture is exploratory and not gated.
- Codex verifies the diff before the run and the counts after.

## Risks
- The 4B editor may not change a face at 1024² on a green key, or may change the pose (then the head-region restore
  keeps the body, but the head may not line up with the neck). The no-op metric and labels show this.
- The chroma matte of the edited image may differ at the head edge (hair, horns): the feathered restore mixes old and
  new alpha there. Labels check halos.
- Removal of a character also removes its baked props (P3 chairs/laptop): may be wrong for "remove the panda" if the
  chair should stay.

## Questions for the reviewer
1. Same starts as Phase 2 (old tone) or the bg-tone composites? I chose Phase 2's for comparability.
2. Is the 2.0 L no-op threshold reasonable as a pre-registered value?
3. Anything that makes the blend arm an unfair comparison (its restore regions are the existing ones from the loop)?

## v2 (2026-12-17, after v1 results; post hoc fixes, for Codex review)
v1 (notes/figures/layers.md "Phase 3 v1"): removals layers 4/4 vs blend 5/16; expressions layers 7/16 vs blend 13/16;
judge 0/20 on removals. Two defects found after unblinding:

1. **Layer edit tone (cause of 7/9 layer expression failures).** `tone_to(edit, green_source)` matches the whole
   green-key image, which is mostly key. 19/20 layer edits got gamma 0.70–0.85 (lightening; 0.70 is the grid floor);
   the one at 1.1 is the only good P3 "surprised" layer candidate. Fix: choose the gamma on CHARACTER pixels inside the
   edit region only: histogram of Lab L over (region ∧ source-matte alpha > 0.5) in the source vs (region ∧
   edited-matte alpha > 0.5) in the raw edit (matte the raw edit first, same chroma_matte), same gamma grid and
   `tone_match.curve`; apply to the edit, re-matte, then the v1 region mix. Logged: both gammas (whole-image v1 rule
   and the new one) for comparison.
2. **Gesture prompt** changed the expression in 8/8 candidates (both arms). Layers arm only: add "Keep the face and
   facial expression exactly unchanged." for gesture edits. (Blend arm unchanged: it is the current loop.)
3. **Judge cannot accept a character removal** (flags expect both characters, identity of the removed character,
   lost objects). Not changed in the loop in this step. Offline only: re-score the 20 existing removal candidates with
   a removal-aware rule (expected characters = chars minus the removed one; identity only for the remaining one;
   lost objects ignored when the judge locates them inside the removed character's start box) using LOOP_JUDGE, and
   compare with the v1 labels. A loop change, if warranted, gets its own review.

Runs: layers arm only, steps 3–5 (expressions + gesture), seeds 101–104, out `runs/layers/phase3/<scene>/layers-v2`;
removals are unchanged (deterministic, no tone step). Blind sheets mix layers-v2 with the SAME blend candidates
(`blind_steps.py --arms layers-v2 blend`, new seed); I have seen the blend candidates, so blinding is partial and the
result is reported as post hoc. Gate unchanged: layers good ≥ blend good per kind. Exactness check as v1.

## Result (2026-12-17)
Removals: layers 4/4 vs blend 5/16 → layer route adopted for "remove <character>" (exact, deterministic), human
review stays (the judge cannot score removals: offline re-score, layers.md). Expressions: v1 7/16, v2 (character tone,
post hoc) 12/16 vs blend 13–15/16 → gate not met; blend stays the expression route. Gesture: 1/4 vs 0/4, exploratory.
