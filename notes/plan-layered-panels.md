# Plan: layered panels instead of whole-image edits (for Codex review, 2026-12-15)

## Why
The remaining loop failures are edits of a flat image by the 4B editor:
- two-shot moves invent structure in the hole or double props;
- "remove the dragon" substitutes a character, and with two monitors in the panel one gets smeared;
- no-op edits pass because the 8B judge can't see that nothing changed.

Data: notes/figures/move-exp.md (blend 4/12 good, remove-paste/matte 0/12), runs/val-2b, journal 2026-12-15. Anuj
asked about a new image-only or encoder-level model. I recommended against it: ~40 real + ~270 synthetic images is far
too little, and the failures are not about text. Instead:
- each panel = a background plate + one RGBA layer per character, combined by a deterministic compositor;
- a move = changing the layer position;
- an edit = a masked edit of one layer, so no-op detection becomes an exact pixel diff on that layer.

Scope stays FLUX.2 klein 4B q8 + A5 LoRA and FLUX 3 Klein; 9B is out. Judge: judge.LOOP_JUDGE (Qwen3-VL-8B 4-bit).
No downloads unless a phase below says so, and then only after Anuj approves name, source and size.

## Phase 0: can we get clean character mattes? (cheap; gate for everything else)
- Generate panda and dragon alone on plain paper, 4 seeds each:
  - generator: the production single route (4B + A5 + refs, short3 prompt + "alone, plain empty paper background, no
    floor, no props");
  - references: the P3 crops of each character, so identity matches the existing panel.
- Variant B: the same prompts, but on a flat key colour ("solid mid-grey background"). The style is monochrome, so a
  colour key won't work; grey is the only cheap key.
- Matte without a new model: in ink line art the character outline is mostly closed. So:
  - flood-fill from the image border through paper-coloured pixels (Lab distance to the border median < t);
  - everything the fill doesn't reach is the character, including the white face inside the outline;
  - then close, remove small specks, and feather 2 px.
  This replaces diff_matte's convex hull, which carried slivers of wall.
- Output: each matte composited over black and over a checkerboard, as one contact sheet. I label each matte
  claude-visual (clean / leaks into background / bites into character).
- **Gate:** ≥3 of 4 clean per character in at least one variant.
- Fallback if it fails: a segmentation model such as BiRefNet. That is a download, so I'd ask Anuj first, with size
  and source.

## Phase 1: is a layered panel as good as a generated one? (the real risk)
Rebuild P3 (runs/007-finish-v3/tone/007-p3-...png) as layers:
- **Plate:** the P3 scene described with no characters ("office with whiteboard, window with skyline, desk"):
  - 4B + A5 text-only, 4 seeds;
  - tone-matched to P3 with tone_to;
  - alternative: FLUX 3.
- **Character layers:** from Phase 0.
  - Props the character touches go in its layer (Panda "sitting on a chair typing on a laptop"). Free props go in the
    plate.
  - Scale: set each layer's height from the P3 judge boxes. Anchor at the bottom-centre of the P3 box.
  - z-order from the boxes (lower box bottom = nearer = on top).
- **Harmonize** (optional, compared both ways): one editor pass ("blend the edges, add contact shadows, same style"),
  then restored to a feathered band of ~0.03 around each layer's matte edge. Characters and plate stay exact
  elsewhere.
- Output: P3 original vs 4 layered versions, without and with harmonize, side by side.
  - Labels: claude-visual. Anuj is asked to label this sheet too, since this is the go/no-go.
  - Question per image: "does this read as one coherent drawing (no pasted look, consistent scale, line weight and
    tone)?"
- **Gate:** ≥2 of 4 layered panels judged coherent (by Anuj if he labels, otherwise by me, marked as such).

## Phase 2: moves on layers vs blend (the comparison Anuj asked for)
- Same 3 instructions as move-exp: "move the panda to the left", "move the dragon to the right", "make the panda a
  little smaller".
- Move = new layer position or scale, recomposite, then harmonize in the band. Seeds 1–4 only affect harmonize, so 4
  candidates per instruction, as in move-exp.
- Same dx and scale values as candidates() uses for blend, so displacement is equal.
- Deterministic checks, logged:
  - pixels outside (old ∪ new layer bbox ∪ harmonize band) are bit-identical to the start composite;
  - the other character's layer is unchanged;
  - prop counts are unchanged by construction, so the count guard is not needed.
- Judge: run the existing guards (other_change, identity, flags) for comparability.
- Labels on seam sheets (scripts/seam_sheet.py), claude-visual. Compare to blend 4/12.
- **Caveat stated in results:** the start images differ. Blend starts from P3, layered from the layered P3, so Phase 1's
  coherence labels are part of the result.

## Phase 3 (only if Phases 1–2 pass; separate plan + Codex review)
- Layer-local edits: removal = drop the layer; expression = masked edit of the character layer (head crop), restored
  to the head box within the layer.
- No-op = mean |ΔL| inside the layer's head box below a threshold. This is exact now, because nothing else moves.
- Integrate into iterate.py as `--layers <manifest.json>` (plate path, layers with path / box / z), and add a
  make_panel.py route that emits layers.
- Interaction poses (hand on shoulder, handover, back to back) can't be layered cleanly. They stay on the FLUX 3 +
  bbox route, edited as flat images with the current loop and review gate.

## Telemetry
- Every phase runs through `scripts/run.py --project dpvd-loop --group layers --name <phase-variant>`.
- Outputs: runs/layers/<phase>/, labels in notes/figures/layers-*.jsonl, summary in notes/figures/layers.md, and a
  journal entry per phase.
- Codex verifies counts and the model/config match (judge.LOOP_JUDGE, A5 LoRA, 4 steps, q8) before I report.

## Cost / time (estimate)
- Phase 0: 16 images × ~18 s. Phase 1: ~4 plates + 8 harmonize passes. Phase 2: 12 harmonize passes + judge.
- Total under ~1 h of compute, sequential, one model in memory at a time.

## Questions for the reviewer
1. Is border flood-fill matting sound for this style (graphite shading, open strokes, hatching that touches the
   border)? What breaks first?
2. Is the Phase 1 coherence test the right go/no-go, and is 4 seeds enough to decide?
3. Harmonize restricted to a band: will a 4-step editor pass produce contact shadows and line continuity in a thin
   band, or just smudge?
4. Is the Phase 2 comparison fair given the different start images? A better design within the constraints?
5. Anything in iterate.py (composite, restore, guards, seam_sheet) that should be reused rather than rewritten?

## Revision after Codex review (notes/codex-review-layered-panels.md: AGREE WITH CHANGES), adopted
1. **Layer model defined up front.** layers.json: `plate` (RGB path); `layers[]` with:
   - `id`, `rgba` path (straight alpha, same size as the panel, transparent outside);
   - `z` (explicit, set by hand per scene, not inferred from judge boxes);
   - `anchor` (bottom-centre px), `scale`;
   - `props` (names of the props baked into this layer).
   The compositor is alpha-over in z order, with no feathering beyond the matte's own 2 px.
2. **Props rule.** A prop goes in a character layer only if the prompt puts it in contact (chair under, laptop under
   hands); otherwise it goes in the plate. The plate prompt must not mention props that are in a layer. Each layer
   records its props, and the plate's inventory is checked for duplicates of them (judge.count), logged.
3. **Phase 0 fails closed, with a rubric.** Per matte, label each of these ok / leak / bite:
   - outline, pale face, ears/horns, shading areas, border-touching strokes.
   Report % character pixels lost and % background kept, estimated against a hand-checked polygon for 2 images per
   character. A matte with any bite or leak on the face or outline is unusable, and its sample stops there.
   **Gate:** ≥3/4 usable per character.
4. **Phase 1, blind and controlled.**
   - Plate: the production route as closely as possible (4B + A5 + the P3 crop of the background as a reference,
     short3-style prompt) and FLUX 3, 2 seeds each.
   - Sheet: randomized and unlabelled. It mixes the layered panels (no harmonize / band / wide) with two controls: the
     original P3 and two FLUX 3 production-route P3 regenerations.
   - Same rubric for every image: coherent drawing? pasted look? scale? line weight / tone?
   - Labels by me, and I ask Anuj to label the same sheet. Disagreements are reported, not resolved by me.
   - 4 seeds is a screen only. A pass means "worth a second scene", not adoption.
5. **Harmonize, three arms.**
   - none;
   - band: the edit restored to the union of 24 px dilations of each layer's alpha edge, feathered 8 px;
   - wide: the edit restored to each layer's bbox + 0.05.
   Shadows and line continuity are labelled separately. The exactness check excludes the feathered pixels and reports
   max |Δ| outside the mask, which must be 0.
6. **Phase 2 on the same locked start.** Both blend (the current `Tools.composite`) and layer-move run from the same
   layered P3 start (the best Phase 1 composite), with the same dx/scale. The realized pixel transform of each
   candidate is logged (judge box of the moved character before/after). Blind seam sheets. The end-to-end figure vs
   the original blend 4/12 is reported separately and marked as not like for like.
7. **No-op claim corrected.** A layer diff proves which pixels changed, not that the requested edit happened. In
   Phase 3 the semantic check and the human label stay. Any pixel threshold is calibrated on no-op and small-edit
   controls (noop_metric.py failed on flat images; on layers it is a hypothesis to test, not a fix).
8. **Cost, honestly.**
   - Generation: Phase 0 ~16 images (~6 min); Phase 1 ~8 plates + 2 FLUX 3 controls + 12 harmonize passes (~20 min);
     Phase 2 ~24 candidates + judge (~25 min).
   - On top of that: matte checking, labelling and sheet building, and Anuj's labels for the Phase 1 sheet.

## Second scene (2026-12-16; Anuj: "proceed with second scene without my labels")
Codex (codex-review-layers-results.md) asked for more evidence before Phase 3. Anuj's Phase 1 labels are still pending;
he asked to go ahead without them, so every label below is claude-visual and the Phase 1 sheet stays open for him.

**Target S2** (production/layers-s2-target.yaml): a new FLUX 3 two-shot that differs from P3 on purpose:
- mirrored sides (dragon LEFT, panda RIGHT), one character standing, a different prop in the plate (wall screen);
- an interaction across the gap (panda points at the screen), which layering could break;
- 1152×768 straight from the production two-shot route (FLUX 3 q8, 16 steps, refs + bbox). No outpaint/tone chain,
  unlike P3.
- Seeds 1–4. Pre-registered: target = lowest seed that passes canon and has no overlap between the characters; the next
  two seeds are the controls.

**Phase 0 on S2:** green-key layers with the production single route (4B + A5), refs = S2 crops
(`layers.py refs --target <S2> --prefix s2`), poses matched to S2, 4 seeds each, chroma matte.
- Pre-registered: per character, the lowest seed whose matte is usable on the fail-closed rubric AND whose pose matches
  S2 (facing direction, arms crossed / pointing). On P3 s1 was used with no picking; here the pose check is needed
  because standing/pointing varies more. Picks and rejects are logged with the reason.

**Phase 1 on S2** (`layers_phase1.py --scene production/layers-s2-scene.yaml`, same code as P3):
- FLUX 3 plates, 2 seeds, plate prompt = S2 without characters and without layer props; background reference = a crop
  of S2 with no character in it.
- Compose with the same head-matched placement; z set by hand per scene.
- Arms: **none only**. Harmonize was 1/4 (Phase 1) and 0/12 (Phase 2), and 4B plates were 0/6, so both are dropped.
- Blind sheet: 2 layered + S2 + 2 controls. Labels claude-visual; the same rubric.

**Phase 2 on S2:** start = the better S2 layered composite (by my blind label; if neither is coherent, stop and report).
- 6 instructions: move the panda to the left / move the dragon to the right (toward each other, tests overlap and z),
  move the dragon to the left / move the panda to the right (toward the frame edge), make the dragon a little smaller,
  make the panda a little bigger.
- Arms: blend (4 candidates, the current loop) and layers-none (1, deterministic). layers-band is dropped (0/12).
- Same iterate.py, judge = LOOP_JUDGE, --rounds 1 --independent --restore.
- Report: per-candidate good rate, blend seed 101 alone vs layers-none (1 vs 1), blend best-of-4; judge pass rates.

**Also checked on S2** (new, cheap): does the panda still point at the screen after layering and after moves? Labelled
as a separate column, because a layer move can keep pixels exact and still break the story.

Cost: ~6 min target, ~3 min layers, ~4 min plates, ~2 min compose, ~25 min Phase 2 (24 blend edits + judge).
