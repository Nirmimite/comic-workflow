## Findings

**AGREE WITH CHANGES**

- **Missing episode-directory guard — bug, lines 60–64.** The plan requires `EPISODE_DIR` to be inside `dev-panda-and-vibe-dragon/.local/episodes/`, but `preflight()` never checks that. The Studio validator also accepts an arbitrary directory. Add a resolved-path containment check before reading or writing episode files.

- **Balloon box mask is only an approximation — bug, lines 96–105.** The `80/110/30` offsets are in the Studio’s 960 display units, and dividing by 960 before multiplying by the image dimensions correctly maps them to art pixels. The tail triangle’s vertices also match `integratedPanel`’s tail geometry. But the bubble mask marks the entire rectangular box; Studio draws a rounded path. This can report overlap in the rounded corners where no balloon is drawn. The mask also omits the rendered stroke. Use a mask of the actual balloon shape if the check is meant to report pixel overlap with the rendered geometry.

- **`--use` candidate handling — mostly correct, with validation gaps, lines 132–134 and 208.** `iterate.py` writes a candidate PNG beside `<candidate>__layers.json`, and its loop manifest contains the `plate` and `layers` fields `recompose()` needs. The exact recomposition check at lines 149–152 correctly rejects a candidate whose manifest does not reproduce its PNG. However, the CLI does not require the supplied path to end in `__layers.json`, verify it belongs to the requested panel, or check that its dimensions fit the integrated template. A wrong candidate can therefore fail unclearly or export art that Studio later rejects as non-square. Validate the manifest name, panel/layer identity, and output dimensions.

- **Generation failure is ignored — bug, lines 204–207.** The script prints `make_layered.py`’s return code but continues to read `status.json`. If a prior status file exists, it may export stale results after a failed generation. Stop immediately on a nonzero return code.

- **Provenance is missing promised fields — bug, lines 139–146 and 153–160.** It records a composite hash and code hashes, but not the spec SHA-256 or layer seeds promised by the plan. Also, `pick_needs_review` stores review data, while the promised pick reasons are not clearly captured as such. Add the spec hash and seeds, and ensure the picked-layer reasons are included. The fields currently written do not contain absolute paths for the checked-in fixture/spec: `rel()` emits paths relative to this repo. But if `--out` or `--use` points outside the repo, `rel()` raises instead of recording a path; that should be handled deliberately.

- **Episode art refusal is per-panel and late — bug, lines 173–183.** The panel’s `art` field is checked before that panel’s copy, so an existing different `art` value is not overwritten. But the script can already have exported earlier panels before encountering a later conflict. Preflight all panel `art` values before exporting any of them.

- **Episode JSON writing differs from Studio — bug, line 218.** Studio’s `saveEpisode()` updates `updatedAt` and `writeJson()` writes through a temporary file followed by rename. This bridge directly overwrites `episode.json`, without updating `updatedAt` or using the atomic write pattern. It preserves the object’s other fields, so the serialization itself should remain readable by Studio; the concern is lost update metadata and a partial-write risk.

- **Flat route — behavior is explicit, but weaker than layered route.** It only runs for a panel named in `--allow-flat`, and provenance marks it `route: flat`; that satisfies the explicit opt-in intent. It does not run a recomposition check, which is expected for a flat image. It also labels loop edits as falling back to blend rather than blocking them.

- **Recompose exactness and placement — correct.** `placed_alpha()` uses the same resize dimensions, integer offsets, crop, and paste placement as [`iterate.py`](../comic-workflow/scripts/iterate.py#L719). The exactness check calls `recompose(man)` and compares maximum per-channel difference against the composite; nonzero difference aborts export.

## Fixture and Studio behavior

The fixture under `runs/stage4/episodes/2026-12-18-stage4-hookup` is **acceptable for Studio validation and rendering with respect to `inside()`**. `inside()` checks that the artwork path stays within the supplied episode directory; neither `validate` nor `renderEpisode` requires that directory to be under `.local/episodes`. The bridge’s own preflight currently lacks the plan’s stricter `.local/episodes` requirement.

The fixture as currently shown has empty `art` values and `selectedAngle: null`. After artwork is exported, asset validation can succeed; rendering still requires selecting an angle first (`renderEpisode`, Studio line 225), and the art must be square (line 228). So the fixture location is fine, but the fixture must satisfy those content prerequisites before a successful render.

**Decision:** AGREE WITH CHANGES — add the episode-root guard, make the balloon mask match the rendered shape, validate `--use` candidates and generation results, complete the promised provenance, preflight all art conflicts, and write `episode.json` using Studio-compatible metadata and atomic-save behavior.