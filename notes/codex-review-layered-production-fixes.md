FIX FIRST

- `--steps` is broken for partial runs: `panel()` always requires `scene.yaml` and both final output files, even when the requested steps stop earlier. Make required files depend on the selected steps.
- The not-adopted manifest concern is resolved: the sample P3 manifest has `layer` for each layer alongside `rgba`, and `iterate.recompose` reads `L["layer"]`.
- The bbox concern is resolved: `make_panel.py` documents the format via `eval/prompts.yaml` as `[top, left, bottom, right]` on a 0–1000 grid. The S2 target YAML uses that convention, and its dragon box `[250, 40, 1000, 450]` matches the documented layout.
- Panel failures are recorded and processing continues; the run writes `status.json` and exits 3 if any panel is not layered. The redundant `if True` and `Exception` in the catch tuple are untidy but do not change that behavior.