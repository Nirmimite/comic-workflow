# Plan: a complete guide to the experiment + make the repo usable by someone else (2026-12-19)

Anuj: "can you create a complete guide of this experiment and steps we tried, what worked what failed, what were the
last results. Anyone who wants to do the same: some code reference to your git repo (see if that needs to be
reformatted/structured first)".

## Assessment of the repo as it stands
- Works for us, not for a newcomer:
  - no README and no requirements file;
  - `scripts/` mixes 41 core tools with 47 one-off `queue_*.sh` run records;
  - 133 notes files with no index;
  - 3 research reports loose at the root.
- Portability: 4 core scripts hard-code `~/.venvs/comic-workflow/bin/python` (export_episode, make_layered, run_layer_chain, stage4_stale_review_test). 5 hard-code the comic repo location (export_episode, extract_crops, letter_page, run.py, stage4_stale_review_test). The queue scripts and `production/007-finish.sh` use absolute `~` and `~/.venvs` paths.
- Git: there is no remote. `.git` is 7.1 GiB, almost all of it loose *unreachable* objects. The largest reachable blob is 0.4 MB, and there's 170 MB of tmp garbage.
- Nothing secret is tracked: the scan for API keys and tokens found none. Tracked files do contain private HF repo ids (`<personal>/dpvd-*`), Anuj's quoted decisions, the OpenRouter spend ledger summary, and crops of the published comics in `data/refs/`.

## Decision: restructure without breaking anything (no moves of scripts)
Moving or renaming scripts would break the exact commands recorded in the journal, run configs (`runs/*/config.json`), queue scripts, commit messages and Codex reviews. So:

1. `README.md` (new, at the root): what it is, the headline results, the hardware it needs, setup, the 3 commands that matter, the repo map, and links to the guide and notes.
2. `docs/GUIDE.md` (new): the complete guide (outline below). It is distilled from `notes/journal.md`, `notes/findings.md`, plan/review notes and the run outputs of the last two days. Every number gets a source pointer.
3. `requirements.txt` (new): pinned top-level packages from the working venv (mflux 0.24.0, mlx 0.32.5, mlx-vlm, trackio, torch/torchvision for DINOv2, transformers, opencv-python, pillow, numpy, PyYAML, huggingface_hub). Generated from `pip freeze` for exactly those names.
4. `scripts/README.md` (new): an index grouped by pipeline stage. Core tools come first, with one-line purpose and entry command. The `queue_*.sh` files are listed as historical run records: exact commands with machine-specific paths, kept so results stay reproducible, not meant to be run as-is.
5. `notes/README.md` (new): what each kind of note is (journal = dated record incl. failures; findings = digest; `plan-*` + `codex-review-*` + `review-*.diff` = the review trail; `figures/` = labels, tables, sheets).
6. `git mv` the three research reports into `docs/research/`. I grep for references first and update any that are found.
7. Portability, a small code change: a new `scripts/paths.py`.

   ```python
   PY = os.environ.get("DPVD_PYTHON", sys.executable)
   COMIC_REPO = Path(os.environ.get("DPVD_COMIC_REPO", ROOT.parent / "dev-panda-and-vibe-dragon"))
   ```

   The 9 hard-coded spots import from it.
   - On this machine the values are identical: every script is launched with the venv python, so `sys.executable` is that venv, and `ROOT.parent / "dev-panda-and-vibe-dragon"` equals the old `Path.home() / "Projects/asadani/tools/dev-panda-and-vibe-dragon"`.
   - Verification:
     1. Print the old and new values side by side before the switch; they must be equal.
     2. `py_compile` all touched files.
     3. `export_episode.py production/stage4-hookup.yaml <hookup episode> --preflight-only` and `--no-generate` into a scratch copy must give a byte-identical `art/*.png`.
     4. `make_layered.py production/context-r2.yaml --steps check` on the existing run must still pass.
   - The queue scripts are not touched (they are historical records).

## Guide outline (docs/GUIDE.md)
1. **Goal and constraints.**
   - What we wanted: local, text-free panel art for a graphite-style comic, plus an existing deterministic compositor.
   - What we ruled out, and why: sub-1B model, vector rigs, 9B.
2. **Hardware and stack.** M5 Pro 24 GB; mflux/mlx versions; what "24 GB" really means (≈10 GB free with apps open).
3. **Architecture that won.** Text-free art from local models, and lettering and layout by the compositor.
   For the art itself:
   - single characters: 4B + LoRA;
   - two-shots: FLUX 3 + bounding boxes;
   - production: layered panels (plate + RGBA layers, automatic pick), with a human pick-sheet sign-off and a balloon-clearance measurement.
4. **Stage by stage: what we tried, numbers, what worked, what failed.** Each gets a table:
   - Stage 1 baselines;
   - Stage 2 data;
   - Stage 3 LoRA A0–A5;
   - the local judge;
   - the edit loop (trials 1–5);
   - layered panels (Phases 0–3);
   - layered production (pick rules v1→v3);
   - Stage 4 hookup;
   - the first real episode ("Context": r1 rejected, r2 latest results).
5. **Last results.**
   - Context r2: TA 29 / FA 0 / FR 1 / TR 2; 0 px overlap; tails on speakers; pending Anuj's pick-sheet sign-off.
   - Hookup and pick-validation numbers.
6. **Lessons**, including the process ones:
   - measure the tool's own logs;
   - check model/config matches;
   - labels before picks;
   - Codex review of plans, diffs and claims;
   - caption truth over data volume;
   - prompt format;
   - template constraints catching script problems.
7. **Costs and time.** OpenRouter $4.12 of $5; run times; training time.
8. **How to reproduce.** Setup, model downloads (gated FLUX 3: the auth lessons), the three entry points (`make_panel.py`, `make_layered.py` → `export_episode.py`, `iterate.py`), and telemetry (`run.py` + Trackio). Also what is not in the repo: images, datasets and LoRAs are private on HF; how to substitute your own characters (refs, captions, triggers).
9. **Code map**, with file references.
10. **Open items and known gaps.**

## Needs Anuj (not done without his OK)
- `git gc --prune=now` to drop the 7.1 GiB of unreachable loose objects. Reachable history is unaffected, but it permanently deletes those objects.
- Publishing: the repo has no remote. Making the code public, so "anyone" can follow the references, would need:
  - his OK and a target (GitHub, public or private);
  - a privacy pass first: private HF ids, quoted decisions, the ledger, `data/refs` crops, the journal's account details.
  - Until then, the guide's code references are repo-relative paths.
- The guide is also published as a private claude.ai page (artifact) that he can share if he chooses.

## Codex review asked for
Is the restructure safe and sufficient? Is the `paths.py` change behaviour-preserving, and is the verification enough? Is anything in the outline missing or misleading relative to the journal and findings? Should anything else be flagged before publishing?
