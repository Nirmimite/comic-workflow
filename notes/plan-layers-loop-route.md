# Plan: layer route as the loop default for moves and removals (for Codex review, 2026-12-17)

Anuj: "run next steps" (step 1 of the list after Phase 3). Evidence (notes/figures/layers.md): layer moves/resizes 9/9
vs blend 0/36; layer removal 4/4 vs blend 5/16; expressions stay blend (layers 12/16 vs 13–15/16). Today the layer
route needs `--move-method layers` and only works with `--independent` (no chaining: src must be the manifest start).

## Change (scripts/iterate.py)
1. **Routing by op when `--layers` is given** (new default `--move-method auto`): move / scale / zoom of a named
   character and "remove the <character>" → layer route; everything else (expressions, gestures, add/remove objects,
   turns) → the existing blend/edit path. Without `--layers`, `auto` = `blend`, so every existing command reproduces.
   Explicit `--move-method layers|blend|...` keeps today's behaviour.
2. **Chaining.** Each layer candidate writes its own manifest `<cand>__layers.json` (plate + tone unchanged; layers
   with their new x/y/scale, removed layer dropped; `parent` = previous manifest). When a layer candidate is accepted,
   `T.layers` / `T.layers_start` move to it, so the next layer op starts from that state. After an accepted non-layer
   edit (a blend expression), the panel is no longer the recomposite of any manifest: layer ops are disabled for the
   rest of the chain and fall back to blend, logged as `layers_disabled_after_step`. (Re-layering an edited panel is
   out of scope.)
3. **Acceptance for layer removals.** The judge cannot score a character removal (offline re-score: 1/20 or 17/20
   with no separation). A layer removal is deterministic and exact, so its candidate is accepted without the judge
   verdict, marked `needs_review: true` and `accept_rule: "layer-removal-exact"`; the judge results are still logged.
   Layer moves keep the existing judge gate.
4. **Review hold.** Today a two-shot move accepted in a chain stops the chain (Codex gate: later steps must not build
   on an unreviewed move). For layer ops the moved/removed content is the untouched original layer, so the chain
   continues; every layer step is listed in `review.json` (step, image, op) and `final.png` is marked needs_review if
   any step is. Blend moves keep the hard stop.
5. **Exactness guard in the loop.** Before acceptance, each layer candidate is checked against the recomposite of its
   own manifest (same code as check_layer_exact.py, max |Δ| must be 0); a mismatch rejects the candidate.

## Validation runs (chained, not independent)
- P3 start `runs/layers/phase1/compose/plate-flux3__s1__none.png`, S2 start `runs/layers/s2/compose/plate-flux3__s1__none.png`.
- Chain A (all layer ops): "move the panda to the left", "make the dragon a little smaller", "remove the panda",
  "make the dragon look surprised" (last one is blend, after layer ops). Candidates 4, rounds 2.
- Chain B (blend first): "make the panda smile", then "move the dragon to the right" → must fall back to blend
  (layer ops disabled), proving the guard.
- Regression: one existing independent command (`--move-method layers`, P3 Phase 2 instructions) must reproduce the
  committed Phase 2 v2 outputs pixel-exactly, and one blend command without `--layers` must route exactly as before
  (dry check of the routing decisions, no generation).
- Labels: claude-visual per accepted step on the chained sheets (instruction done, nothing else changed, coherent);
  exactness per layer step; Codex verifies diff before and results after.

## Not in this step
Expression reliability (step 2: expression reference images, its own plan), re-layering edited panels, Phase 1 for
new production panels (a production panel still needs plates + green layers + compose before layer ops apply).

## Questions for the reviewer
1. Is skipping the judge for exact layer removals (needs_review kept) acceptable, given the re-score evidence?
2. Is continuing the chain after layer moves (instead of the hard stop) acceptable when every step is in review.json?
3. Anything in the manifest-per-candidate chaining that could desynchronise from the image (e.g. after a restore)?

## Revision after Codex review (notes/codex-review-layers-loop-route.md: AGREE WITH CHANGES), adopted
1. Default stays `--move-method blend`; `auto` is opt-in. `auto` without `--layers` routes exactly like blend.
   Routing decisions (and "layer op not recognised → blend") are logged per step.
2. Source of truth = the manifest whose composite is the current image (`T.layers_start`). Every layer candidate writes
   `<cand>__layers.json` (parent, plate, tone, layers with x/y/scale/z, placed `rgba`, source `layer`, `layer_head`).
   If the current image is not that composite (after an accepted blend edit), layer ops fall back to blend
   (`layers_disabled`). Restore on layer candidates stays a no-op by construction: `seam_region` = old+new alpha bboxes
   of the CURRENT manifest's placed layers + 4σ; the in-loop exactness guard rejects any candidate that does not equal
   the recomposite of its own manifest after restore.
3. **No unattended continuation.** Layer removals bypass the judge verdict but are HELD, not accepted
   (`accept_rule: "layer-removal-exact"`, needs_review); layer moves keep the judge gate and the existing hard stop.
   In a chain, both stop the chain and save `held-for-review.png` + `held-for-review__layers.json`. Continuation =
   a new run with `--start held-for-review.png --layers held-for-review__layers.json` after review.
4. Validation (each with `--restore`): P3 chain via held manifests: move panda left → (simulated review, labelled
   claude-visual) dragon a little smaller → remove panda → move the dragon left (a move after a removal) → make the
   dragon look surprised (blend). S2: "make the panda smile" then "move the dragon to the right" in one chained run
   (fallback after a blend edit is logged if the smile is accepted). Asserts: each held/accepted image recomposes
   exactly from its manifest; held steps stop the chain. Regressions: P3 Phase 2 layers-none-v2 independent command
   reproduces pixel-exactly; routing dry check without `--layers` = blend for all Phase 2/3 instructions.
