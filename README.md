# comic-workflow

Local, text-free panel art for the *Dev Panda & Vibe Dragon* comic, a graphite-and-ink 4-panel strip. It runs on one
24 GB Apple Silicon laptop with MLX. Each stage was evaluated in turn, with telemetry on model runs and independent
review of plans, diffs and claims. The comic's own compositor adds the balloons, lettering and footer; this repo makes
the art.

**Read the guide first:** [`docs/GUIDE.md`](docs/GUIDE.md). It covers what we tried, what worked and what failed, the
latest results, how to reproduce them, and a code map. The counts are small (n = 4 to 36), from one comic, labelled
mostly by the coding agent.

## Results in brief

**Since 2026-12-25 the pipeline runs on FLUX.2 klein 4B (Apache-2.0) only, with no LoRA.** FLUX 3 Image Klein's licence
(section 4(b)) forbids using its outputs to improve a similar model, and every dpvd LoRA was trained on them and on other
restricted generator outputs; under section 8 a breach ends that licence. `make_panel.py`, `iterate.py` and layered plates use
the base 4B model with reference crops and the long canon prompt; `gen_batch.load()` refuses FLUX 3 and any LoRA that fails
the licence gate (`scripts/licence_gate.py`, `data/source-terms.yaml`). The results below describe the earlier experiments.

| Panel type | Approach | Result |
|---|---|---|
| Single character | FLUX.2 klein 4B + our LoRA (trained locally, 512², rank 16) + reference crops, short caption-style prompts | A5 with references: identity margin 0.349, the best of our LoRA checkpoints (Qwen-Image's 0.353 was too heavy for production) |
| Two characters | FLUX 3 Image Klein + reference crops + bounding boxes | Placement 8/8 |

**A correction:** 123 of the 365 A4/A5 training-caption records point at the wrong source file. A5's scores stand,
but the credit to recaptioning is not established (`docs/GUIDE.md` §4).

**Production: layered panels.** A background plate plus one RGBA layer per character, with an automatic layer pick.
In two test scenes, moves and removals became exact layer operations:

| Operation | Layers (one deterministic candidate per instruction) | Repaint loop (four candidates per instruction) |
|---|---|---|
| Moves | 9/9 | 0/36 candidates |
| Removals | 4/4 (props go with the layer) | 5/16 candidates; a good one in 3/4 instructions |

**First real episode ("Context", revision 2):**
- Pick vs labels written beforehand: TA 29 / FA 0 / FR 1 / TR 2.
- 0 px balloon overlap.
- Every tail tip within 0.03 panel widths of its speaker.
- It is still a proof, pending the author's pick-sheet sign-off.

**What the automation can't check, so a human does:** pose, gesture, expression strength and cut-off bodies. The local
judge (Qwen3-VL-8B) is advisory.

## Setup (Apple Silicon, ≥24 GB, Python 3.13)
```bash
python3.13 -m venv ~/.venvs/comic-workflow
~/.venvs/comic-workflow/bin/pip install -r requirements.txt
export DPVD_COMIC_REPO=/path/to/comic-repo   # or put the path in ./paths.local; default: sibling folder dev-panda-and-vibe-dragon
```
Also needs Node for the comic repo's compositor (`npm ci --ignore-scripts` in its `framework/`) and the private A5 LoRA
for single-character generation. Entry points and the full workflow: `docs/GUIDE.md` §8.

## Layout
| Path | Contents |
|---|---|
| `docs/GUIDE.md` | the guide |
| `docs/research/` | the three research reports the project started from |
| `scripts/` | all tools; index in `scripts/README.md` (`queue_*.sh` are run records, not entry points) |
| `eval/` | held-out prompts and scoring (`score.py`) |
| `production/` | panel and episode specs (YAML) |
| `train/configs/` | LoRA training configs (mflux-train) |
| `data/` | reference crops, coverage grid, prompt packs, captions, judge calibration (images and datasets git-ignored) |
| `notes/` | journal, findings, plans, independent reviews, labels; index in `notes/README.md` |

Not in git: generated images (`runs/`), training data, LoRA weights and the labelled eval set.
- The LoRAs, training configs and an eval snapshot are uploaded to private Hugging Face repos.
- Other generated images exist only on the original machine.
- Git does track 10 reference crops, captions, manifests, scores and label files.

To use it with your own two characters, write a cast (`casts/<name>/`: names, triggers, canon checks, refs, LoRA)
and set `COMIC_CAST`; see `docs/GUIDE.md` §8.
