# Plan: Stage 4, layered panels into the comic repo (for Codex review, then Anuj's OK; 2026-12-18)

Anuj: "go with 1" (Stage 4 hookup: opt-in, pick sheet a required check, plan first because the comic repo is public).

## What the comic repo has (read, not changed yet)
- `dev-panda-and-vibe-dragon/framework`: episodes live in ignored `../.local/episodes/<id>/` (episode.json, art/,
  pipeline.json, reviews/). `studio.mjs render` composes local art + exact dialogue; the default template
  `integrated-grid-v1` needs 4 **square** PNG/JPEG panels and draws the balloon over the **upper 43%** of each panel
  (bubble box y 0.03–0.42; the art must leave that region clear of faces/horns).
- Artwork stage (SKILL.md step 5): "only Producer calls built-in tool" (Codex's image tool); Visual reviewer inspects
  the actual art. `pipeline.py check` hashes every artifact listed in a stage's `artifacts`; any change makes the
  review stale. Render runs without pipeline.json too (legacy proof, no production approval).
- Repo rules (docs/security.md): public; commits with the public noreply identity, **no co-author trailers**.

## Design: the bridge lives here (private, local); the public repo gets docs only
1. **New `scripts/export_episode.py SPEC.yaml EPISODE_DIR`** (comic-workflow). SPEC = a make_layered spec whose panel
   ids are the episode's panel ids. Steps:
   a. Preflight (new, before any GPU): EPISODE_DIR is inside `dev-panda-and-vibe-dragon/.local/episodes/`;
      episode.json exists; every spec panel id exists in it; template integrated-grid-v1 → spec `size` must be
      square [1024, 1024]; every character bbox top ≥ 450 (0–1000) so heads sit below the balloon region (0.42 +
      margin); plate text must ask for a plain upper area.
   b. Run `make_layered.py` unchanged (run.py, Trackio project dpvd-loop, group stage4) into
      `runs/layers/episodes/<episode-id>/`.
   c. Per panel, export only if status = layered (no silent flat fallback; `--allow-flat PANEL` copies the flat
      target and marks it `route: flat`). Writes into the episode: `art/<pid>.png` (the composite, byte copy),
      `art/<pid>.provenance.json` (route, models + LoRA file + hashes, seeds, spec sha256, picks, pick reasons,
      `needs_review` list, composite sha256, manifest path relative to comic-workflow, clearance numbers below) and
      `art/<pid>.pick-sheet.png`. No absolute paths, no private-repo paths beyond the relative manifest name.
   d. Clearance (new, measured from the manifest's RGBA layers, exact): per character, the share of its alpha above
      y = 0.42·H and the top of its head box; reported, and a panel with any character alpha above 0.42·H is
      flagged `balloon_overlap` in needs_review (not auto-fixed).
   e. Episode panel `art` field: set to `art/<pid>.png` only if empty or already pointing there; otherwise refuse.
   Re-export after a loop edit (`iterate.py --layers`) overwrites art + provenance → the artwork review goes stale
   by the existing hash check. Nothing new in pipeline.py.
2. **Public comic repo, docs only** (no code, no model or path details beyond "a local layered-panel tool"):
   - `framework/skills/comic-production/SKILL.md` step 5 and `references/pipeline-gates.md`: an alternative
     artwork route: art made by a local tool outside Codex. The Producer lists `art/<pid>.provenance.json` and
     `art/<pid>.pick-sheet.png` as artwork-stage artifacts; the Visual reviewer must inspect the pick sheet (layer
     vs target crop: gesture, head turn, cut-off torso, logos/text) and every `needs_review` item; the artwork
     stage cannot pass while a listed item has no evidence line.
   - `framework/docs/production-pipeline.md`: one paragraph saying the same.
   - Commit locally with the repo's identity and no trailers; **push only on Anuj's OK**.

## Validation (hookup test; not a story, not a publishable episode)
- A test episode `.local/episodes/<date>-stage4-hookup` (ignored), created with `studio.mjs init`, integrated-grid-v1,
  4 panels: two two-shots (one seated + one standing; one with z overlap), one panda single, one dragon single;
  scenes written now; placeholder dialogue ≤ 12 words marked "hookup test". No pipeline.json (legacy proof).
- Specs written and committed before the run; my pre-pick labels on the label sheets (as in v3).
- Pass criteria: (1) preflight rejects a deliberately bad spec (non-square; bbox top 300) before GPU;
  (2) 4/4 panels layered, manifests exact (max diff 0); (3) clearance: no character alpha above 0.42·H, or flagged;
  (4) `studio.mjs validate` and `render` succeed on the episode; (5) a loop move on one panel + re-export changes the
  art hash and provenance; (6) 390 px preview and whole master labelled by me (face/horn clearance under balloons,
  tails point at the speakers, reads as one page) and shown to Anuj.
- Not claimed: story quality, production approval, publishability.

## Risks / open
- Square two-shots with both figures in the lower 55% are new: make_layered's two-shots so far were 1152×768 with
  bbox tops 100–400. Seated poses fit; standing full figures get small. If the target route can't keep heads low,
  report it; options then: bust/medium shots (bbox bottom 1000, figure cut at the waist; the fit_bottom path).
- The pick sheet is a human gate the code can't enforce; the docs make it a receipt item.
- Who signs off the pick sheet in production: Anuj, or the Codex Visual reviewer? (Anuj's call.)

## Questions for the reviewer
1. Is "bridge private, docs-only public change" the right split, and does anything in the plan leak private paths or
   model data into the public repo?
2. Are the preflight + clearance checks enough to make the integrated template's balloon region safe?
3. Is the validation enough to call the hookup working (not the art quality)?

## Revision after Codex review (notes/codex-review-stage4-hookup.md: AGREE WITH CHANGES), adopted
1. Telemetry stays local: run.py calls `trackio.init` without a `space_id` (checked: scripts/run.py:251), so the
   dashboard is the local one on 127.0.0.1; nothing is synced to an HF Space. Run configs record local paths; that
   is fine locally and none of it is copied into the episode or the public repo.
2. Episode contract: the bridge never writes dialogue or story fields; it only sets panel `art`. The test episode
   supplies the full integrated contract itself: `selectedAngle` set via `studio.mjs select`, one dialogue item
   per panel with `speaker`, `text` (≤ 12 words), `anchorX`, `anchorY` (0.43–0.95) and `bubble` inside the upper
   43%; `copyrightYear` from init. Bridge preflight runs `studio.mjs validate` (structure only) before GPU.
3. Clearance: the bbox ≥ 450 rule and the alpha check are nominal pre-checks. New exact check after render: each
   character's alpha vs **that panel's own** bubble box and tail triangle (from episode.json geometry, in art
   pixels); any overlap → `balloon_overlap` in needs_review. The rendered page and 390 px preview stay a required
   visual check.
4. Stale reviews: tested on a separate pipeline-enabled fixture (a copy of the test episode with pipeline.json and
   a hand-filled artwork receipt marked as a fixture): `pipeline.py check --through artwork` passes, then a
   re-export after a loop move makes it fail with "review stale". Pass criterion (5) becomes this test.

## Result so far (2026-12-18; runs/layers/episodes/2026-12-18-stage4-hookup, labels notes/figures/stage4-hookup-labels.jsonl)
- Preflight: both bad specs rejected before any model (non-square p1; panda bbox top 300); an episode dir outside
  the allowed roots rejected.
- Targets: all 4 square targets kept the figures in the lower half under an empty wall (FLUX 3 bbox two-shots and
  the 4B single route both followed "upper half empty").
- Pick (frozen v3, labels committed before it): 24 seeds, labelled usable 23 / unusable 1.
  TA 22, FR 1 (p1 panda s1: judge logo gate "yes" on the faint round mark I called minor), FA 1 (p4 panda s3: pose
  mismatch, frontal with the laptop centred; the known gap; not picked, s1 was), TR 0.
  Facing flip exercised for the first time: p2 panda n_neg 4 / n_pos 0 -> all mirrored; matches my labels (all 4
  face left, target faces right). Picks: p1 panda s2 + dragon s1, p2 panda s1 (mirrored), p3 dragon s1, p4 dragon s1 +
  panda s1. 4/4 layered; every manifest recomposes exactly (max diff 0).
- Clearance (exact, bubble h 0.30 in the test episode): bubble overlap 0 px on all 4 panels. Highest character
  pixel: p3 dragon horn tips at y 0.418 (0.01% of its alpha above 0.42 -> flagged above_balloon_line), others
  0.449-0.605. Tails touch the speaker as intended: p1 panda 41 px, p4 dragon 226 px.
- Composites (claude-visual, not blind): all 4 read as one drawing; p2 panda is larger than in its target (head
  matched placement) with its head top at 0.449; p1/p4 dragons run off the bottom edge (fit_bottom).
- Loop move on p1 ("move the dragon to the left"): layer route, 2/2 candidates judge-accepted, exact (max diff 0),
  held for review; clearance of r1-1-s101 still 0 bubble px.
- Anuj "ok" -> `npm ci --ignore-scripts` in the comic repo's framework/ (26 locked packages, node_modules 14 MB,
  git-ignored; comic repo status stays clean).
- Export: preflight ok (studio validate structure passes), 4/4 exported with provenance + pick sheet;
  `studio.mjs validate` (assets) valid. Render: first attempt failed "Select an angle" (select had failed earlier
  without node_modules; rerun), then "Panel p4: integrated balloon overflow": my placeholder line was too long for the
  0.30 bubble; studio's measured fit caught it; shortened the fixture text (art unchanged); render ok, 2048 master +
  390 preview (renders/df7aea232c52ff74).
- Rendered page (claude-visual): balloons clear of every face; but the p2 and p3 tails pointed at empty wall (my
  fixture anchorX 0.5; the figures sit at x 0.33/0.36). Added to the bridge (post-hoc, after seeing the render):
  per character `tip_dist` (tail tip to nearest pixel of the speaker, in panel widths) and `anchor_hint` (head-top
  centre); tip_dist > 0.03 -> needs_review `tail_off_speaker`. It flags exactly p2 (0.047) and p3 (0.056); p1/p4
  0.0002/0.0003. Fixture anchors set from the hints, re-export (0 flags), re-render (renders/b33e153c2b088730): all
  four tails land on their speakers.
- Stale-review mechanics test (scripts/stage4_stale_review_test.py; synthetic receipts, so it shows a change
  invalidates a recorded receipt, not that a genuine review passed; fixture receipts filled by the script and labelled as
  such): pipeline check --through artwork passes, re-export p1 from the loop candidate r1-1-s101 (provenance records
  "loop edit exported ... judge verdict is not approval"), check fails "review stale: artifacts or contract changed".
  PASS.
- Pass criteria: (1) yes, (2) yes 4/4 exact, (3) yes 0 bubble px (p3 horn tips flagged above 0.42), (4) yes after the
  fixture-text fix, (5) yes, (6) rendered page labelled by me, shown to Anuj. Pending: Codex results check, the
  public docs change (needs Anuj's OK), who signs the pick sheet.

## Codex results check (notes/codex-review-stage4-results.md: AGREE WITH CHANGES)
Adopted: the stale-review test is a mechanics test (synthetic receipts); tip_dist matters only for the speaker (the
p1 dragon 0.379 and p4 panda 0.319 are non-speaker distances, never flagged); the rendered-page labels are mine
(render.json visualReview stays "pending"; nothing records approval). Not adopted, with evidence: (a) "p1 panda s1
accepted by the judge": pick.json p1 panda row seed 1 has pass.canon false (logo answer "yes", expected no) and the
pick is s2, so it is a false reject as written; (b) "anchorX/anchorY is the bubble anchor, not the tail tip": in
studio.mjs:176 the balloon path runs `L ${ax} ${ay}` with ax = anchorX*size, ay = anchorY*size, so the anchor is
the tail tip.

## Anuj's decision and the public docs change (2026-12-18)
Anuj: "apply the docs change, I'll sign the pick sheet". Applied in dev-panda-and-vibe-dragon as local commit
c8454ce (identity asadani noreply, no trailers, per its docs/security.md; NOT pushed): SKILL.md step 5,
references/pipeline-gates.md, docs/production-pipeline.md. The user signs every pick sheet; the independent Visual
reviewer quotes that verdict and covers every other needs_review item; stated as a review requirement the validator
cannot check. Codex review notes/codex-review-stage4-public-docs.md (AGREE WITH CHANGES: pick sheet only for layered
panels, human requirement vs code check, declared artifacts) adopted; the bridge now refuses a layered export with
no pick sheet. Leak scan of the diff (model names, paths, private repo, email): none. Comic repo tests: node 24/24
pass; Python tests/ 8 errors in test_intake (macOS /var tempdir symlink), identical without the change; skill tests OK.
