# Plan: plate tone guard for layered panels (for Codex review, 2026-12-17)

Anuj: "run next steps" (after the S2 report; next step 1 = plate tone guard). Anuj looked at the P3 Phase 1 blind sheet
and said "looked fine" for the whole sheet (recorded in notes/figures/layers-phase1-anuj.jsonl, sheet-level, no per-tile
labels; my labels were 6/15 coherent: 3/3 controls, 3/12 layered). Disagreement reported, not resolved.

## Problem
`cmd_compose` tones every plate with `iterate.tone_to(plate, target)`: the gamma that brings the WHOLE plate's lightness
histogram closest to the WHOLE target's. The target holds two dark graphite characters; the plate is an empty room. So
the plate is darkened to make up for characters it does not have, and then the characters are pasted on top.
Plate gammas so far (grid 0.7–1.8):

| scene | plate | gamma | my label of the composite |
|---|---|---|---|
| P3 | flux3 s1 | 1.60 | coherent, mild pasted look |
| P3 | flux3 s2 | 1.45 | coherent, mild pasted look |
| P3 | 4b s1 | 1.25 | not (photographic plate) |
| P3 | 4b s2 | 0.85 | not (photographic plate) |
| S2 | flux3 s1 | 0.95 | coherent (non-blind, v2) |
| S2 | flux3 s2 | 1.60 | not: wall darker and scratchier than the characters |

## Change (scripts/layers_phase1.py only)
1. `tone_bg(plate, target, boxes, pad=0.02)`: same gamma grid (0.7–1.8, step 0.05) and same `tone_match.curve`
   (paper range protected), but both histograms (32 bins of Lab L, like `tone_hist`) are computed only on pixels OUTSIDE
   the target's judge character boxes (target.locate.json, LOOP_JUDGE), each padded by `pad`. Same mask on plate and
   target (same W×H). Downsample to 256 px wide first, as tone_to does.
2. Guard, pre-registered before any output is seen: accept the gamma only if 0.80 ≤ gamma ≤ 1.25. Outside it the plate
   is flagged `tone_guard: "fail"` in the manifest (still composed, so the blind labels test the guard; in production a
   failed plate is dropped, not forced). Also logged: `bg_dL` = |median L of plate background − median L of target
   background| after toning, and tone distance before/after.
3. CLI: `compose --tone {full,bg}` (default `full` = unchanged behaviour, so existing runs reproduce) and
   `--compose-dir NAME` (default `compose`), so the new composites go to `<out>/compose-tg/` and do not overwrite the
   Phase 2 starts. The manifest keeps the key `plate_tone.gamma`, so `iterate.py` layer moves and
   `check_layer_exact.py` work unchanged; it adds `plate_tone.method = "bg"`, the mask pad and the guard result.
4. `sheet --compose-dir NAME --with OLD_DIR`: blind sheet in `<out>/NAME/` mixing the new `__none` composites, the old
   `__none` composites from OLD_DIR (full-image tone) and the controls (target + 2 controls), shuffled with a fixed seed.
   If the new gamma equals the old one, the two images are identical; both still go in (labelled separately) and the
   tie is reported.

Layers, placement (head match + fit_bottom), z and plates are unchanged. No generation: compose needs the judge only
(locate for placement + plate prop counts), so it runs in a few minutes per scene, one model in memory.

## Runs
- P3: `layers_phase1.py compose --tone bg --compose-dir compose-tg --out runs/layers/phase1` then the sheet
  (4 new + 4 old + 3 controls = 11 images).
- S2: same with `--scene production/layers-s2-scene.yaml --out runs/layers/s2` (2 new + 2 old + 3 controls = 7).
- Each wrapped in `scripts/run.py --project dpvd-loop --group layers` (Trackio + runs/ telemetry).

## Labels and gate
- Same rubric as Phase 1: coherent drawing? pasted look? scale? line weight / tone? Labelled by me (claude-visual)
  from the sheets BEFORE opening the key. Caveat stated: I have seen these plates and the old composites, and the 4b
  plates are recognisable by their photographic look, so blinding is partial. Anuj is asked to label too.
- Pass: (a) bg-tone composites coherent ≥ full-tone composites coherent on the same plates, and (b) S2 flux3-s2 becomes
  coherent or is flagged by the guard. Also reported: does the guard flag agree with the labels (per plate)?
- Photographic 4b plates are a style failure, not a tone failure; the guard is not expected to fix them and they are
  reported separately.
- Codex verifies the diff before the run and the counts after, against the files.

## Not in this step
Contact shadows, gesture adaptation, Phase 3 (layer-local removals / expressions). Each gets its own plan + review after
this one.

## Questions for the reviewer
1. Is excluding the padded judge boxes enough, or should the mask also drop the props in the character layers (the
   dragon's chair in S2 is inside his box, so it is excluded already)?
2. Are 0.80–1.25 sensible guard bounds, given the old gammas above (I set them before any bg-tone output exists)?
3. Is mixing old and new composites in one blind sheet the right comparison, or should they be separate sheets?

## Result (2026-12-17)
Pass on both criteria (bg 4/6 vs full 3/6 coherent; S2 flux3 s2 now coherent). The pre-registered guard mis-flagged 2
coherent plates, so it is diagnostic only, not a drop rule. Details: notes/figures/layers.md "Plate tone guard".
