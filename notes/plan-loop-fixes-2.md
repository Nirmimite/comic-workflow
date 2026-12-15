# Plan: fix the remaining edit-loop issues (for Codex review, 2026-12-15)

Context: same loop as notes/plan-loop-fixes.md (FLUX.2 klein 4B + A5 LoRA editor, Qwen3-VL-8B judge, M5 Pro 24 GB,
local only, no 9B). Trial 4 result (my visual labels, 96 candidates): 28/32 tuned + 10/12 held-out instructions end
with a good image; judge precision 0.92 / recall 0.88. Data: runs/loop-trial4/*/loop.jsonl,
notes/figures/loop-trial4-human.jsonl. Code: scripts/iterate.py.

## Issue 1: two-shot moves (2/4 candidates bad, no guard catches it; now held for human review)
Current method (`Tools.composite`): cut the character's box, fill the hole with flat paper colour, paste the cut
shifted, then a whole-panel "blend the seams" edit, then restore start pixels outside old∪new box (+0.05).
Failures: the editor turns the flat hole into a stub of the whiteboard frame, or redraws a second laptop.
Proposed:
- **1a Remove-then-paste.** Step 1: editor "remove the {who}" edit, restored to the who box (removal edits are our most
  reliable op: 23/25 good). This gives a coherent background plate where the character was. Step 2: paste the
  original character cut (feathered) at the shifted position on the plate. Step 3: a seam-blend edit restored to a
  band around the paste rectangle only (not the vacated hole, which is already clean). Hypothesis: no hole for the
  editor to invent stubs in, and the blend sees a small region so it can't redraw a laptop.
- **1b Count guard.** For each inventory object whose box overlaps the old∪new region, ask the judge "How many {o}s
  are in this picture?" on start and candidate crops of the seam region; fail if the count changed. Targets the
  doubled laptop.
- Evaluation: 2 move instructions × (old method, 1a) × 4 seeds on panel P3 + the 4 trial-4 move candidates for 1b;
  I label by eye. Keep the human-review gate unless 1a+1b give 0 bad accepts on this set (and even then keep a flag
  `--review-moves` defaulting on; the sample is tiny).

## Issue 2: no-op edits pass ("look sleepy" on an already-sleepy dragon; the "is the change clearly visible"
compare said yes)
Proposed: a deterministic **in-region change** metric. With --restore, an expression/remove/add edit only changes
its allowed region; measure mean |ΔL| and edge change (Sobel, as in scripts/region_diff.py) inside that region,
start vs candidate. Fail as `no_change` if below a threshold calibrated on trial-4 edit candidates (human-good vs the
2 no-ops). For edits without a region, compute it over the whole panel. Also log a judge pre-check "does the start
already satisfy it?"; when that says yes and every candidate is a no-op, end the step as `already_satisfied`
(start kept, reported separately from accept/give-up).

## Issue 3: turn check too strict (5 of 10 human-good turns rejected)
Trial-4 data (10 good / 4 bad turn candidates):
- panda-p1 (4 good, all rejected): the "turned more toward right" compare said no on all 4.
- duo-p3 r1-6-s101 (good): rejected only by id_drop 0.084 > 0.08.
- dragon-p2 r2 (2 good): other_change = yes (false); the 2 bad dragon-p2 candidates were also other_change = yes
  (correctly: ghost plant, duplicated mug).
Proposed:
- 3a Ask the turned-more compare on **character crops** (start box crop vs candidate box crop) instead of full
  panels, and ask it in **both orders** ("which image shows X turned more toward the right: 1 or 2?"), pass if
  consistent. Calibrate variants offline on all trial-3+4 turn candidates (judge only, no generation) and pick the
  one with best agreement with my labels.
- 3b Identity limit for turns 0.08 → 0.15 (good turns range 0.007–0.139; bad ones are caught by other guards, not
  by identity).
- 3c Keep other_change for turns (it is right half the time and catches real ghosts); since crop_turn restores
  outside the crop, ask other_change only on the crop region? (open question)

## Order
3a calibration (cheap, judge only) → 2 calibration (pixel metric, no generation) → implement 3 + 2 → 1a/1b
experiment → trial 5 = trial-4 instruction set + held-out, labels, per-type metrics, commit.

## Questions for the reviewer
- Is remove-then-paste sound, or will the removal edit also invent structure? Better idea within the constraints?
- Is an in-region pixel threshold reasonable for no-op detection given tone matching noise?
- Both-orders compare for turns: worth it, or is a crop yes/no on "facing right" enough?
- Anything wrong with the evaluation (small sets, labels by me = an AI visual labeller, not the user)?
