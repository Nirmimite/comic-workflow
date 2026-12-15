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

## Phase 1: is a layered P3 coherent? (2026-12-15, runs/layers/phase1)
- Inputs:
  - plates: FLUX 3 q8 16 steps, or 4B + A5 4 steps, 2 seeds each, P3 wall crop as reference;
  - layers: the Phase 0 green s1 pair (pre-registered);
  - placement: head boxes from LOOP_JUDGE (P3 heads), with explicit z (panda over dragon).
- Harmonize: one 4B edit restored to (band) the alpha-edge band plus a shadow strip under each figure, or (wide) the
  layer bbox + 0.05. Exact outside the mask: max diff 0 for all 8.
- Controls: the original P3, plus FLUX 3 regenerations at seeds 2 and 3 replayed through P3's own finishing chain
  (outpaint 0.78 → 0.82 → tone).
- Bug caught: v1 matched layer tone on P3's character boxes. Gamma pinned at 1.8 for every layer, so the characters
  came out near-black. v1 is archived in v1-gamma-bug/; v2 has layer tone off.
- Blind sheet runs/layers/phase1/blind-sheet.png (15 images, shuffled, key in blind-key.json). Labels in
  notes/figures/layers-phase1-labels.jsonl. Labeller: claude-visual, labelled by number before opening the key. The
  plate route is recognisable by eye, so the blinding is partial.

| arm | coherent |
|---|---|
| controls (P3 + 2 FLUX 3 regenerations) | 3/3 |
| FLUX 3 plate, no harmonize | **2/2** (mild: characters crisper than the plate, no contact shadow) |
| FLUX 3 plate, band harmonize | 1/2 (one dark graphite aura around the figures) |
| FLUX 3 plate, wide harmonize | 0/2 (aura; a pale rectangle where the edit was restored) |
| 4B + A5 plate (any) | 0/6 (photographic office: the LoRA style doesn't hold with no character in the prompt) |

- **Screen passed** for FLUX 3 plates with no harmonize. Harmonize hurts more than it helps. Anuj's labels of the same
  blind sheet are pending; this is the go/no-go.
- Locked start for Phase 2: plate-flux3__s1__none (blind #13). #10 has a drawn panel border from its plate.

## Phase 2: moves on the same locked start (2026-12-15, runs/layers/phase2, queue scripts/queue_layers_phase2.sh)
- Start: plate-flux3__s1__none (Phase 1 blind #13).
- Instructions (as in move-exp): "move the panda to the left", "move the dragon to the right", "make the panda a little
  smaller".
- Settings: dx ±0.08 / scale 0.85 from candidates(); 1 round, --independent, --restore; judge LOOP_JUDGE (8B).
- `--move-method layers` (iterate.py `Tools.layer_move`) re-places the character's original layer image, scaled about
  the bottom-centre of its judge box, and recomposites. An identity move reproduces the start bit-exactly.
- Blind labels: notes/figures/layers-phase2-labels.jsonl (per-step shuffled sheets
  runs/layers/phase2/blind-step{1,2,3}*.png; claude-visual, labelled by letter before opening blind-key.json).

| arm | candidates good (primary) | 1-vs-1 (seed 101) | judge passed |
|---|---|---|---|
| **layers, no harmonize** | **3/3** | 3/3 | 3/3 |
| blend (current loop) | 0/12 | 0/3 | 12/12 |
| layers + band harmonize | 0/12 | 0/3 | 12/12 |

- Blend failures:
  - a pale washed rectangle where the restore region meets the edit, in 9/12;
  - a vertical whiteboard-frame stub;
  - a second laptop;
  - a whiteboard washed white, with a ghost skyline inside it.
- Band-harmonize failures: a white halo or a dark graphite aura around the moved figure in 12/12. The 4B edit lightens
  near edges, and the restore band makes that visible.
- Layers-none: the plate is complete behind the characters, so the vacated area shows real background (the whiteboard
  frame end appears when the dragon moves right). There is nothing for the editor to invent.
- **The 8B judge passed all 27 candidates.** Its guards don't see halos or washes, so on this panel judge acceptance
  says nothing about move quality.
- Not like for like with move-exp: blend was 4/12 on the original P3 and is 0/12 here. The start differs; this start's
  plate is lighter, which may make washes more visible. Only one panel and 3 instructions: this is a feasibility screen.
- Codex verification (notes/codex-review-layers-results.md): all counts confirmed.
  - The Phase 2 judge model is recorded in each run's stdout.log (`judge=mlx-community/Qwen3-VL-8B-Instruct-4bit` in
    runs/20261215-13{3841,4835,5047}-phase2-*/stdout.log). iterate.py now also writes judge / move_method / layers
    into loop.jsonl's start event.
  - Codex's caveats, accepted:
    - Phase 1 is a provisional screen until Anuj labels the blind sheet.
    - Phase 0 has no pixel-loss estimate.
    - Layers-none has 3 candidates against 12 for each of the other arms.
  - **Next: more evidence before Phase 3** (Anuj's labels; a second scene and more instructions).
