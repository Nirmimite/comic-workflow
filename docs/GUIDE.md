# Making a graphite-style comic locally: a complete guide to the experiment

How we produced text-free panel art for the *Dev Panda & Vibe Dragon* comic on one 24 GB Apple Silicon laptop:
- what we tried, in order;
- what worked and what failed;
- the latest results;
- how to reproduce it with this repo, and what that takes.

Written 2026-12-19. Every number has a source:
- `notes/journal.md`, the dated record, including failures and corrections;
- `notes/findings.md`, the per-stage digest;
- the plan and review notes named inline.

Codex, a second agent running read-only, checked this guide's numbers against those sources (`notes/codex-review-guide-restructure-results.md`). Its corrections are applied here.

**Who labelled what.** Labels marked *mine* were made by Claude (the coding agent doing the work) looking at the images, usually with one labeller and sometimes not blind. They are not the author's (Anuj's) labels. Anuj's own decisions are quoted where they exist. Small counts below (n = 4 to 36) are evidence about this comic and these models, not general benchmarks.

---

## 1. The goal and the constraints

The comic is a 4-panel strip: detailed graphite and ink on warm paper, with two recurring characters.
- **Panda:** the junior. Round black-and-white face, complete dark spectacles, hoodie.
- **Dragon:** the wise one. Angular snout, horns, whiskers; adult proportions, no clothing.

The published episodes were made with a cloud image model. The goal was to make the panel art **on the laptop**, keep the characters consistent, and record everything for an article series.

**What ran where.** Production generation, LoRA training, the judge and all scoring ran locally. Two things used a cloud API (OpenRouter): teacher images for the training set, and one vision-LLM audit of that set.

**What we decided before writing code:**
- **A hybrid.** An image model draws panel art with *no text in it* (that's the objective; the model still sometimes drew lettering or balloon fragments, which were caught in review). A deterministic compositor adds balloons, lettering, layout and footer. The comic repo already had that compositor: `integrated-grid-v1`, a 2048² 2×2 page with editable SVG balloons.
- **No vector character rigs.** They suit flat styles, not graphite shading.
- **No sub-1B specialist model.** The research reports (`docs/research/`) put that at weeks to months of R&D, for worse prompt-following.
- **Data audit first.** The reports could not see the art. Looking at it showed:
  - 001 draws Dragon as a baby quadruped, 005/006 put him in a robe, and the apologise draft gives him glasses. All break canon, so those Dragon images were excluded.
  - Only about 18 Panda and 13 Dragon instances are on-model, below our planning heuristic of about 25 per character for a LoRA.

**Constraints**
- Teacher spend was capped at $5.
- Datasets and LoRAs stay in private Hugging Face repos.
- Licence gate: an image may enter a training set only if every model that made or edited it allows training on its
  outputs (`data/source-terms.yaml`, checked by `scripts/licence_gate.py`; no entry means blocked). Record a new
  generator's terms before its first image is used. FLUX 3 Image Klein (licence 4(b)) and Hunyuan outputs are blocked.
- Runs go through a telemetry wrapper.
- Plans, diffs and result claims are reviewed by Codex before acting. Coverage was broad, not literally every action.

## 2. Hardware and stack

| | |
|---|---|
| Machine | Apple M5 Pro, 24 GB unified memory, macOS 27 |
| Python / venv | 3.13, venv outside the repo (`~/.venvs/comic-workflow`) |
| Generation and training | mflux 0.24.0 on MLX 0.32.5 |
| Local judge | Qwen3-VL-8B-Instruct 4-bit via mlx-vlm |
| Scoring | DINOv2 identity margin, CLIP, Lab tone distance (`eval/score.py`) |
| Telemetry | `scripts/run.py` + Trackio (`trackio show`) |
| Compositor | the comic repo's `framework/` (Node; `scripts/studio.mjs`, `scripts/pipeline.py`) |

**"24 GB" is not 24 GB.** With a browser and editors open, macOS reported 11.5 GB used and about 10 GB available. Runs launched through `run.py` log memory at start. Image models load one at a time; the edit loop keeps the judge resident while it switches image generators.

## 3. The architecture that came out of it

```
script & story (comic repo) ─┐
                             ├─> panel spec (YAML) ─> text-free art ─> export (provenance, pick sheet,
character refs + LoRA ───────┘                                            balloon clearance) ─> compositor
                                                                                                  (balloons, footer)
```

**The art, by panel type**

| Panel | Model setup | Speed |
|---|---|---|
| Single character | FLUX.2 klein 4B q8 + our A5 LoRA + 2 reference crops, short caption-style prompt | ~15–28 s/image |
| Two characters | FLUX 3 Image Klein q8 + reference crops + bounding boxes | ~85 s |

**Production route: layered panels** (as built through 2026-12-24; since 2026-12-25 the models changed and layering is
a manually reviewed retry for rejected flat two-shots, see section 5)
1. A target composition.
2. Each character regenerated alone on green: 4 seeds, keyed to RGBA.
3. An automatic layer pick.
4. A FLUX 3 background plate.
5. Composited so the panel recomposes **exactly** from its manifest.

Moves, resizes and removals are then layer operations, not repaints.

**Gates**
- Spec preflight.
- My labels committed *before* the automatic pick (for measuring the pick).
- A mandatory human pick-sheet sign-off.
- Balloon clearance measured against the real balloon geometry.
- The comic repo's own review receipts (`pipeline.py`).

---

## 4. Stage by stage: what we tried

### Stage 1: baselines without training (journal 2026-12-12 → 13)

| Model | single-char identity margin | two-shot placement | s/img | peak |
|---|---|---|---|---|
| FLUX.2 klein 4B q8, refs | 0.309 | 6/8 | 36* | 12.4 GB |
| FLUX 3 Klein q8, refs | 0.293 | 8/8 | 96* | 11.2 GB |
| FLUX 3 Klein q8, refs + bboxes | — | 8/8; Dragon regional margin 0.360 → 0.449 | ~95 | — |
| Qwen-Image-2.1 q4 | 0.353 | 8/8 | 251 | 22.6 GB |
| FLUX.2 klein 9B q6 | 3/20 images, then killed under critical memory pressure (13 Dec) | — | 117–178 | ~23.2 GB |

\*Both FLUX baselines ran under about 12–13 GB of swap.

**Worked:**
- References carry identity.
- FLUX 3 already placed two characters 8/8. Bounding boxes mainly improved Dragon's identity inside his region.

**Failed:**
- References anchor the *viewpoint* to their own three-quarter views, so rear views, profiles and strong expressions fail.
- Qwen: the best raw identity number, but the wrong rendering density, and too heavy.
- 9B ran out of memory. Anuj then set the scope: "no 9B; 4B and FLUX 3 only".

### Stage 2: building a dataset (journal 2026-12-13)

**Sources**
- **Comic crops:** 43 in total, 28 from published episodes and 15 from drafts (`seamless`, `apologise`): Panda, Dragon and two-shots. Balloons and text were removed with a FLUX 3 edit; 2 crops came out with defects, including a third ear.
- **Fill:**
  - Local FLUX 3 images.
  - Teacher models via OpenRouter: **$3.9728 generation + $0.1438 audit = $4.1166 of the $5 cap** (local ledger `data/incoming/openrouter/ledger.jsonl`, git-ignored).

| Teacher | Acceptance (bulk approvals, so an upper bound) | $ per approved cell (batch 02/03) |
|---|---|---|
| Hunyuan | 158/161 | ≈ $0.0066 |
| Nano Banana 3 | 119/119 | ≈ $0.027 |
| Seedream | 9/9 | ≈ $0.018 |
| FLUX 3.1 | 9/9 | ≈ $0.0083 |

**Tooling**
- Coverage grid: `data/coverage.yaml`.
- Prompt packs: `scripts/make_prompts.py`.
- Sheet splitting and cleanup: `scripts/intake_cells.py`. It has no content deduplication.
- Click-through approval: `scripts/review_server.py`.

**The audit.** A vision-LLM audit (`scripts/vlm_audit.py`) of the 365 training images flagged 236 (65%) with at least one issue. About 140 single-character view captions didn't match the image: **the captions described what was requested, not what was drawn.** The audit itself is noisy (unreliable left/right, view calls that contradict themselves), so only coarse view classes were acted on.

### Stage 3: LoRA training (journal 2026-12-13 → 14)

**Setup**
- Base: FLUX.2 klein *base* 4B, q8, 512², rank 16 on all blocks, gradient checkpointing, low-RAM.
- One joint LoRA for both characters plus style, applied at inference to the *distilled* 4B.
- Configs: `train/configs/`.

**Local training fits:**
- Whole-system peak was about 17–19 GB.
- The 30-step smoke run measured about 3.3 s/step.
- The full A5 run (1,388 steps) took 143.5 min.

| Run (@ step 1320) | eval prompts | single margin | two-shot placement | tone dist |
|---|---|---|---|---|
| A1 refs | long | 0.308 | 0.70 | 0.529 |
| A1 refs | short | 0.330 | **1.00** | 0.460 |
| A2 refs | short | 0.326 | 1.00 | 0.511 |
| A3 refs | short2 | 0.329 | 1.00 | 0.500 |
| A4 refs | short2 | 0.327 | 1.00 | 0.477 |
| **A5 refs** | short3 | **0.349** | 1.00 | 0.500 |
| **A5 text-only** | short3 | **0.352** | 1.00 | 0.706 |
| A6 refs | short3 | 0.340 | 1.00 | 0.513 |
| A6 text-only | short3 | 0.316 | 1.00 | 0.711 |

The eval prompts changed between rows (long → short → short2 → short3), so tone and small margin differences across them are not like-for-like.

**What moved the numbers**
1. **Prompt format.** Short caption-style prompts took two-shot placement from 0.70 to 1.00 with the *same* A1 LoRA. That is the cleanest result in this stage.
2. **A5: recaptioning plus class nouns.** A5 rewrote view captions from the audit, dropped 98 images using the recorded audit mappings (89 teacher cells, 9 local FLUX), and added class nouns to the triggers ("dvpnda panda", "vbdrgn wingless dragon").
   - At A4 step 440, the trigger "dvpnda" drew a *human man* in a hoodie. With class nouns, A5 kept a panda and a dragon throughout.
   - A5 is the best LoRA checkpoint we tested for single-character identity.
3. **40 real crops already taught identity and style (A0).** A LoRA trained on the base model transfers to the distilled 4B.

**⚠ Correction found while writing this guide (2026-12-19).** For 123 of the 365 training images, the A4/A5 caption records point at the *wrong source file*: a Hunyuan cell with the same filename. The real images came from Nano Banana (105), FLUX 3.1 (9) and Seedream (9).
- I verified this by hashing every training PNG against its recorded source and against every cell.
- The trained pixels were the right images. But A5's audit-driven drops and view rewrites for those 123 were decided from another image's audit.
- Codex's re-application of the A5 rules with correct mappings gives 95 drops and 49 rewrites instead of 98 and 53, with 33 inclusion decisions changing. I have not re-run that independently.
- **So A5's measured scores stand, but "caption truth caused the gain" is not established.** The class nouns changed at the same time.

**A6: the retrain on corrected sources (2026-12-20).** `fix_caption_sources.py` re-points the 123 records by content hash, and `a4_prop_captions.py` recomputes the A4 prop step on the true sources (35 captions change). Then the A5 rules run unchanged: 270 kept, 95 dropped, 49 rewrites, 350 images, same training settings, evaluated at step 1,320 like A5 (the full runs ended at 1,388 and 1,400 steps). Per-image provenance is in `data/train-manifests/train-data-A6-provenance.jsonl`.
- **A6 does not beat A5.** Panda is about unchanged (paired single margin −0.003 and −0.011). Dragon is lower on this eval set: the paired single-character margin drops by about 0.03 (A6 better on 1–2 of 6 images), and the two-shot Dragon margin falls from 0.30 to 0.23.
- Visually the two are near-identical at both seeds (`notes/figures/A5-vs-A6-refs-s{42,7}.png`). One canon difference: at seed 42, "Dragon leans over" grows wings with A5 and not with A6.
- The fair reading: **correcting the caption provenance did not help, and Dragon came out lower in both arms on this eval set.** Two seeds × 6 singles per character cannot say how general that drop is. The cause of A5's gain over A4 stays unresolved.
- `casts/dpvd/cast.yaml` still loads A5. A6 is the one whose training records are correct.

**Still failing at A5**
- Pure profiles come out three-quarter.
- Text-only Panda loses his spectacles.
- With references, a `</>` logo appears on the hoodie.
- "Dragon leans over" grows wings.

**Not run:**
- separate per-character LoRAs (B);
- MOSS-Image (C).

FLUX 3 + bounding boxes solved two-shot placement instead.

**Trainability.** mflux 0.24 trains only FLUX.2 klein, Z-Image, ERNIE and Krea 2. FLUX 3 and MOSS LoRAs would need cloud CUDA tooling.

### The local judge (journal 2026-12-14; `notes/figures/judge-bakeoff.md`)

| model | s/img | peak GB | false alarms on published art | catches vs cloud audit | left/right locate |
|---|---|---|---|---|---|
| Qwen3-VL-4B 4-bit | 3.2 | 4.0 | 0.32 | 0.56 | 0.95 |
| **Qwen3-VL-8B 4-bit** | 6.0 | 6.4 | **0.16** | 0.52 | 0.95 |

Dropped:
- InternVL3.5-1B and Qwen3-VL-2B flagged nearly everything.
- MiniCPM-V-4.6 parsed only 39.5% of answers.

**What the judge can't do:**
- score a character removal;
- detect a no-op edit (8B passes 7/10);
- see seams and halos;
- judge "surprised".

Across both layered scenes it passed 25 of 36 bad blend moves. **Treat it as advisory.**

One process error to avoid: early calibrations ran on the 4B judge while the loop used the 8B. Both are now pinned to one constant, `judge.LOOP_JUDGE`.

### The edit loop (`scripts/iterate.py`; journal 2026-12-14 → 15)

Each instruction ("make the panda smaller", "turn the dragon left") becomes an action plus a check. The judge verifies, and guards reject identity drift. Trials 1–2 set up the pass rates and guards.

Metrics with ambiguous instructions excluded (`notes/figures/loop-trial{3,4,5}-metrics.md`):

| trial | instructions with a good accepted image | candidate precision | candidate recall |
|---|---|---|---|
| 3 | 18/31 | 28/30 | 28/43 |
| 4 (tuned + held-out-1) | 38/43 | 67/73 | 67/72 |
| 5 (+ held-out-2) | 45/52 | 78/86 | 78/87 |

The trials changed instruction sets and guards between runs, and 80 of the 112 trial-5 labels were carried forward. So this table tracks progress; it is not a controlled before/after test.

**Fixed along the way:**
- Edits erasing whiteboards: paste the source back outside the edited region.
- Object removal: via the judge's object boxes.
- Turns: pose-preserving crop turns.
- Tone: tone-match after every edit.

**Failed:**
- No-op detection.
- Two-shot moves by repainting.
- The editor can't remove sweat, or one of two monitors.

### Layered panels (journal 2026-12-15 → 17; `notes/plan-layered-panels.md`, `notes/figures/layers.md`)

Anuj asked whether to change base model or train at the encoder level. The diagnosis was that the remaining failures were 4B *editing* limits, and about 300 images is far too few for a new model. So we separated the characters from the background instead.

**Phase 0, mattes.**
- Border flood-fill fails: whisker loops enclose background.
- A grey key bites holes in the grey laptop.
- **A green chroma key works 8/8.** The model keeps characters monochrome on #00ff00; despill to grey.

**Phase 1, coherence.**
- FLUX 3 plate + layers (no harmonize): 2/2.
- 4B+A5 plates: 0/6 (photographic).
- Harmonize passes add halos.

**Phases 2–3, operations.** Two scenes, one labeller (me). Layers give 1 deterministic candidate per instruction against 4 repaint candidates. Some fixes were post hoc and partly relabelled unblind.

| operation | layers | blend (repaint loop) |
|---|---|---|
| moves / resizes | **9/9, exact** | 0/36 candidates |
| remove a character | **4/4, exact** (but the layer's props go with it: removing Dragon removes his chair) | 5/16 candidates; ≥1 good candidate in 3/4 instructions |
| expression edits | 12/16 | 13–15/16 |

Expressions stay on the blend route. Adding feature text to the editor prompt (`--expr-detail`) took "surprised" from 7/16 to 13/16, with smiles unchanged at 16/16. That result is exploratory (4 candidates per cell); the smile control is weak because the S2 start already smiled.

**Bugs found on the way, instructive for anyone building this:**
- **Floating panda.** Head-matched placement floated a full-body layer above the floor. Fix: `fit_bottom`.
- **Ghost chair back.** The restore pasted outside the judge box, which missed the chair. Fix: restore to the moved layer's alpha bbox.
- **Wrong tone source.** Expression edits were tone-matched to the whole green image, washing out the figure. Fix: match on the character's own pixels.

### Layered production (journal 2026-12-18; `scripts/make_layered.py`, `notes/plan-layered-pick-v3.md`)

Per panel the flow is: target + control → 4 green layer seeds per character → automatic pick → FLUX 3 plates → compose → exactness check → pick sheet.

**Pick rules.** The pick takes the **first seed that passes**; there is no quality ranking. Each version fails closed:
- **v1** rejected all 16 known-good seeds.
- **v2** passed 15/16. Its validation on 6 hard panels: TA 18 / FA 4 / FR 6 / TR 7 (TA = true accept, FA = false accept, FR = false reject, TR = true reject).
- **v3:**
  - **Visible green:** measured on the composited layer. The old "residue" gate measured spill that despill already removes, and made dragons unlayerable.
  - **Facing:** a DINO mirror margin. All layers flip if ≥3 seeds have a margin below −0.01 and none above +0.01; otherwise a negative seed fails.
  - **Canon gates:** the judge checks spectacles and logos. They were calibrated before use: the logo gate caught 5 confirmed logos and 1 borderline; the glasses gate had only 1 known negative. Wings and clothing are logged only.
  - **Support declaration:** a seated pose must declare what it sits on.

**v3 results**

| Test | TA | FA | FR | TR | Notes |
|---|---|---|---|---|---|
| Fit on earlier labels, after relabels | 27 | 5 | 2 | 1 | Raw: 22 / 10 / 2 / 1, plus 1 uncertain. The relabels were 4 mirrored layers and one correction. |
| Fresh test, labels committed before the pick | 19 | 3 | 1 | 1 | |

In the fresh test, S14 **picked an unusable Dragon**: he raises a claw where the target points, and that went into the composite.

**Pose, gesture, head turn and cut-off torsos are human checks on the pick sheet.**

### Stage 4: hooking into the comic repo (journal 2026-12-18; `notes/plan-stage4-hookup.md`)

`scripts/export_episode.py` is the bridge.

**Preflight** runs before any model:
- the episode root;
- panel ids;
- exactly 1024×1024 art for the template;
- any declared bbox top ≥ 450/1000 (it cannot check where an unboxed figure will land);
- the comic repo's own validator.

**Export**, per panel:
1. Recomposes the manifest and requires it to match exactly.
2. Writes:
   - `art/<id>.png`;
   - `art/<id>.provenance.json`: seeds, models, git SHA, picks and **balloon clearance**. Clearance rasterises the real balloon and tail and measures character pixels under the balloon and the tail-tip distance to the speaker.
   - `art/<id>.pick-sheet.png`.
3. Sets the episode's art field atomically.

**Hookup test**
- Both deliberately bad specs were refused.
- 4/4 panels layered, exact.
- Pick vs my labels: TA 22 / FA 1 / FR 1 / TR 0.
- 0 px balloon overlap, but p3's horn tips sat at 0.418 and were flagged `above_balloon_line`.
- Tails that pointed at an empty wall led to the `tail_off_speaker` check.
- A re-export after an edit made the comic repo's artwork review stale, as intended. The test (`scripts/stage4_stale_review_test.py`: PASS) uses **synthetic fixture receipts**, not real reviews.

The comic repo's docs gained the layered route; that commit is local and not pushed. Anuj signs every pick sheet himself.

### The first real episode: "Context" (journal 2026-12-18 → 19)

**Pitch.** Anuj's correction on the first pitch: "dragon is a wiser one, panda is the junior". Ideas now follow the published shape:
1. Panda's excited claim;
2. Dragon's one calm question;
3. Panda doubles down;
4. Dragon's dry reframe.

He picked "Context".

**Template check.** The template caught a script problem before any art: Dragon's last line wrapped to 4 lines at the fixed 85 px font, and the balloon area holds 3. Anuj chose a shorter line: "Reading isn't understanding. We've all read the docs."

**Review.** Codex reviewed brief, research, story and art plan as an independent reviewer. It sent the art plan back once: show the measured wrap, and note that `bg_ref_box` doesn't reserve the balloon area.

**Revision 1: one character per panel, alternating (as in published episode 004)**
- Pick vs my labels: TA 14 / FA 0 / FR 1 / TR 1.
- With no bboxes, two targets ignored "small in the lower half": Panda's head in p1 (7,972 px under the balloon) and Dragon's horns in p4 (736 px).
- Fixed with one layer-exact shrink (0.85) on p1 and p4. Overlap went to 0 px.
- **Anuj rejected it:** "results re not good, each panel has just 1 character". He chose 4 panels with both characters in each.

**Revision 2: two-shots** (Panda left facing right, Dragon right facing left; the speaker has the balloon and the listener reacts)
- Bounding boxes controlled height: figure tops landed on the bbox tops (Dragon about 0.47, Panda 0.52–0.55).
- Pick vs my labels: **TA 29 / FA 0 / FR 1 / TR 2.** Both true rejects are laptop-lid logos caught by the logo gate.
- 8 of the 32 green-layer seeds are byte-identical to revision 1's (same seed and pose text), so the two runs aren't fully independent.
- **0 px balloon overlap on all four panels, with no edits.**

Tail tip to nearest speaker pixel, in panel widths (tolerance 0.03): p1 0.012, p2 0.014, p3 0.008, p4 0.013. The tips stop just short of the speaker; they don't touch.

## 5. Where things stand (latest results)

**Since 2026-12-25 the pipeline runs on FLUX.2 klein 4B (Apache-2.0) only, with no LoRA.** FLUX 3 Image Klein's licence
(section 4(b)) forbids using its outputs to improve a similar model, and every dpvd LoRA was trained on them and on other
restricted generator outputs; under section 8 a breach ends that licence. `make_panel.py`, `iterate.py` and layered plates use
the base 4B model with reference crops and the long canon prompt; `gen_batch.load()` refuses FLUX 3 and any LoRA that fails
the licence gate (`scripts/licence_gate.py`, `data/source-terms.yaml`). The results below describe the earlier experiments.

**Two-shot routing (since 2026-12-27; notes/plan-layered-staging.md item 8).**
- Two-shots go flat first (`make_panel.py`). The review is the router: a flat two-shot rejected at review is eligible for
  a layered retry with an `anchor: bbox` spec. Write the stub with `scripts/layered_spec_stub.py PANEL_SPEC --panel ID
  --seed S --flat <rejected image> [--plate TEXT]`, fill in every TODO (preflight refuses a spec with one), then run
  `make_layered.py`.
- The layered composite needs its own review and pick-sheet sign-off to ship. A failed retry leaves the flat rejected.
  There is no automatic judge-based routing (the judge was not validated against the author's reject labels).
- Why only rejected flats (layered-blind, 10 cells; author's labels, all reviewed from Claude's, none independent):
  - Rescue: on the 7 cells whose flat was rejected, the layered image was never rejected (4 usable, 3 fix). All 7 are
    rescued by the note-based rule, 5/7 if every check the flat failed must pass. They are 5 distinct layer pairs.
  - Controls: on the 3 cells whose flat was usable, layered was worse on 2/3 against the same round's flat verdicts,
    and on 3/3 against the prod-blind verdicts. Adopting the route for flats that pass is not supported by the data.
- Staging rules (`props` such as a desk layer, `height_ratio`, `contact`; `scripts/staging.py`) are **experimental**:
  no production spec uses them. In the staging round (6 cells, v1 layered vs v2 with the rules; `notes/figures/staging-readout.md`)
  the author's labels gave 2 better / 1 worse / 3 equal, and Claude's 3 / 0 / 3, against a pre-registered criterion of
  at least 4 better and none worse.
  - Worked, by the staging ticks: one shared desk, Panda on the floor with Dragon at the desk, a chair on the floor
    instead of on a desk, back to back and touching.
  - Did not: a hand on a shoulder (contact only slides layers sideways). The one worse cell (e12) has byte-identical
    character layers in both arms; only the plate changed.

- **Context r4** (2026-12-27, `production/context-r4.yaml`, `runs/layers/episodes/2026-12-27-context-r4/`) regenerates
  the episode on FLUX.2 klein 4B with `anchor: bbox`. It waits for Anuj's pick-sheet sign-off; r2 below used FLUX 3 and
  A5 and will not be published as an episode.
- **Context r2 was a proof, not a finished comic** (retired models).
  - Rendered: `runs/stage4/episodes/2026-12-18-context-r2-proof/`.
  - **Pending:**
    1. Anuj's verdict on each of the four pick sheets;
    2. then Codex's artwork review quoting that verdict;
    3. the artwork gate;
    4. the real render and the layout review.
  - Visible issues for that review: the bottom edge crops Dragon's feet in p1–p3 (p4's tail reaches the edge) and Panda's chair in p1–p2; in p2 Panda looks at his laptop, not at Dragon.
- **Measured automatically:** matte quality, identity, facing, spectacles, logos, layer exactness, balloon overlap, tail distance.
- **Not measured automatically:** pose, gesture, expression strength, cut-off bodies, story acting. These are human checks, by design.
- Single-character panels only get a height guard when the spec has bboxes. Two-shots with bboxes were the more reliable route for this template.

## 6. Lessons

1. **Prompt format was the biggest clean win.** Short caption-style prompts took two-shot placement from 0.70 to 1.00 with the same LoRA. Data fixes looked important too, but see the A5 correction: verify your provenance before crediting them.
2. **Separate the characters from the background** when you need edits. In our two scenes, deterministic layer moves were 9/9 against 0/36 repaint candidates, and layer removals 4/4 against 5/16 repaint candidates (a good repaint existed for 3 of 4 removal instructions).
3. **The judge is a filter, not a reviewer.** Keep a human on what it can't see, and name those checks.
4. **Commit labels before the automatic decision runs, then compare.** Our own labels drift: blind relabelling agreed 18/20. Count against raw labels as well as corrected ones.
5. **Measure what you think you measure:**
   - "Xet hangs" were buffered writes; `du` stayed flat while the download ran at about 13 MB/s.
   - mflux writes training loss only into checkpoint zips.
   - A calibration ran on a different judge than the loop.
   - Same-named files from different teacher models silently swapped the audit records behind 123 training images.
6. **Let the template fail loudly.** Fixed font, no shrinking, a bounded balloon area. That caught a 4-line script line before any GPU time.
7. **Independent review works both ways.**
   - Codex caught missing evidence (the wrap), stale facts and the caption-mapping bug above.
   - We corrected Codex too. It once called a pick "accepted" whose canon check had failed, and it asked for artwork at a pre-generation gate.
   - Neither side's claims were taken without checking the files.
8. **Gated models.** Debug Hugging Face access with `HfApi().whoami()` and `auth_check(repo)`, not `hf download` errors. The same "requires approval" message covered three different causes.

## 7. Cost and time

| Item | Cost / time |
|---|---|
| Teacher images (OpenRouter) | $3.9728 generation + $0.1438 vision audit = $4.1166 of the $5 cap |
| Model downloads (the four baseline models) | 97 GB using mflux's own allow patterns (`scripts/mflux_patterns.json`), instead of 143 GB |
| LoRA training | A5: 1,388 steps at 512², rank 16, 143.5 min wall; A6: 1,400 steps, 159 min wall (peak swap 12.3 GB) |
| LoRA eval | A5 @1320: ~11 min per arm (refs / text-only); A6 @1320: 20.1 min text-only, 14.0 min with refs (machine under swap load) |
| Layered episode | Context r2, 4 two-shot panels: 32.9 min summed subprocess time over 24 steps, excluding labelling and review (35.5 min from first start to last finish, which includes my labelling pause) |

## 8. How to reproduce

**What it takes:** Apple Silicon with ≥24 GB, macOS, Python 3.13, Node (for the compositor). Close other GPU-heavy apps. The `requirements.txt` pins are the tested environment; a fresh install from them hasn't been verified on a second machine.

**Not in this repo:**
- generated images;
- training data;
- the LoRA weights (`train/loras/A5-step0001320.safetensors`, which `make_panel.py` and `iterate.py` load);
- the labelled eval set.

The LoRAs, configs and an eval snapshot are in private Hugging Face repos. Git does track 10 reference crops (`data/refs/`), captions, manifests, scores and label files.

**Using your own characters: write a cast.** Everything character-specific lives in a cast folder, `casts/<name>/`, not in the code:
- `cast.yaml`:
  - character ids, names and short descriptions (the judge's locate prompt);
  - LoRA trigger plus class noun, and the style token;
  - canon paragraphs and reference crops;
  - the canon yes/no questions the layer pick asks, and which of them are gates;
  - pose references for turns;
  - the LoRA path.
- `checklist.py`: the anatomy checklist (prompt, JSON schema and flag rules) used by the judge and the dataset audit.

Copy `casts/dpvd/`, edit it, and run with `COMIC_CAST=casts/<name>`. The pipeline supports **exactly two characters**: two-shots, identity margins and the edit loop assume a pair. Either character can appear alone in a single-character panel.

You still need, for your characters:
- reference crops;
- a LoRA trained on captions of what is drawn, with class nouns after the triggers;
- a calibration of the canon gates (see the layered-production section).

`tests/test_cast.py` checks that the cast reproduces the pre-refactor behaviour on recorded inputs, and that a renamed cast carries none of our names. The scripts that built this comic's dataset (`make_prompts.py`, `openrouter_gen.py`, `vlm_audit.py`'s cost ledger, `build_data_A5.py`) and some experiment scripts remain records of this project rather than general tools.

**Setup**
```bash
python3.13 -m venv ~/.venvs/comic-workflow
~/.venvs/comic-workflow/bin/pip install -r requirements.txt
export DPVD_COMIC_REPO=/abs/path/to/comic-repo          # has framework/ (compositor) and comics/; or write it in ./paths.local
(cd "$DPVD_COMIC_REPO/framework" && npm ci --ignore-scripts)
~/.venvs/comic-workflow/bin/hf auth login                # FLUX 3 Image Klein is gated: accept its terms with the SAME account
```

**One layered episode, end to end.** Run each model step through `scripts/run.py` for telemetry.
The episode must already exist in the comic repo with its four panels filled in: `scene`, `alt`, and dialogue with `bubble` and `anchorX/anchorY`. Create it with `node scripts/studio.mjs init <slug>` and select an angle. The comic repo's brief/story/art-plan stages fill the panels; an empty `panels` list fails preflight. Replace the example values below with yours.
```bash
PY=~/.venvs/comic-workflow/bin/python
SLUG=2026-12-18-context                                  # example: the episode folder name
SPEC=production/context-r2.yaml                          # its panel ids must equal the episode's panel ids
EP="$DPVD_COMIC_REPO/.local/episodes/$SLUG"
OUT=runs/layers/episodes/$SLUG-r2
$PY scripts/export_episode.py $SPEC "$EP" --preflight-only
$PY scripts/make_layered.py $SPEC --out $OUT --steps target,green
$PY scripts/label_sheet_layers.py $SPEC $OUT          # makes label sheets only; write your labels to a file and commit it
$PY scripts/make_layered.py $SPEC --out $OUT --steps pick,plates,compose,check,sheet
$PY scripts/export_episode.py $SPEC "$EP" --no-generate --out $OUT
# a layer-exact edit on a panel (moves/resizes are held for review); name every character in the panel
$PY scripts/iterate.py --start $OUT/p1/p1.png --layers $OUT/p1/p1__layers.json \
    --instruct "make the panda a little smaller" --chars panda --chars dragon --move-method auto --out $OUT/p1/loop
~/.venvs/comic-workflow/bin/trackio show                 # live dashboard
```

Single panels without layers: `scripts/make_panel.py <spec.yaml> --out <dir>` (usage in its docstring). Its spec format is in `production/panels-demo.yaml`.

## 9. Code map

| Area | Files |
|---|---|
| Telemetry | `scripts/run.py`, `scripts/train_loss.py`, `scripts/sync_downloads.py`, `scripts/watch_results.sh` |
| Eval | `eval/prompts.yaml`, `eval/score.py` (DINOv2 identity margin, leakage, CLIP, tone), `scripts/gen_batch.py`, `scripts/sheet_compare.py`, `scripts/build_gallery.py` |
| Data | `data/coverage.yaml`, `scripts/extract_crops.py`, `scripts/cleanup_crops.py`, `scripts/make_prompts.py`, `scripts/openrouter_gen.py`, `scripts/intake_cells.py`, `scripts/review_server.py`, `scripts/vlm_audit.py`, `scripts/build_data_A5.py` |
| Training | `train/configs/*.json` (mflux-train from the repo root: `data` is relative to the config file, `output_path` to the working directory; resuming from a checkpoint reads the data root recorded in its `run.json`) |
| Generation | `scripts/make_panel.py`, `scripts/outpaint_panel.py`, `scripts/tone_match.py` |
| Judge | `scripts/judge.py` (`LOOP_JUDGE`), `scripts/calibrate_canon_judge.py`, `scripts/judge_*.py` |
| Edit loop | `scripts/iterate.py`, `scripts/region_diff.py`, `scripts/noop_metric.py`, `scripts/loop_metrics.py` |
| Layers | `scripts/layers.py`, `scripts/layers_phase1.py`, `scripts/make_layered.py`, `scripts/check_layer_exact.py`, `scripts/label_sheet_layers.py`, `scripts/refit_pick.py` |
| Comic-repo bridge | `scripts/export_episode.py`, `scripts/stage4_stale_review_test.py`; `scripts/letter_page.py` is the earlier 007 lettering experiment |
| Specs | `production/*.yaml` (`context-r2.yaml` is the current two-shot episode spec) |
| Paths | `scripts/paths.py` (`DPVD_PYTHON`, `DPVD_COMIC_REPO`) |

`scripts/README.md` lists every script. The `queue_*.sh` files are the exact commands behind logged results. They contain machine-specific paths and are records, not entry points.

## 10. Open items

- Context r4: Anuj's pick-sheet sign-off, then the artwork review, render and layout review. Lettering: Anuj accepted the 72px exception to the 16px preview minimum for this episode on r3 ("Fine I believe we can pick this"); r4 keeps the same dialogue.
- ~~A5 or A6 as the default LoRA~~: moot since 2026-12-25 (no LoRA; licence terms).
- Staging: a hand-on-shoulder contact needs a vertical rule or a different pose; the e09 monitor faced away from Dragon.
- Single-character panels: add a height guard without bboxes, or prefer two-shots.
- The `--expr-detail` default is still Anuj's call.
- 007 redo: the blind A/B sheet was shown to Anuj. "Looked fine" is recorded against it, but that attribution was assumed, not confirmed, and there was no per-row preference, so there's no comparative verdict yet.
- Never run: the Codex batch-04 data pack.
- Contact shadows under layered characters are absent.
- A pointing gesture doesn't follow a layer move.
