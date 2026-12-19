# notes/

The written record of the experiment. Start with `../docs/GUIDE.md`. Come here for detail and evidence.

| File / pattern | What it is |
|---|---|
| `journal.md` | The dated lab notebook: every step, number, failure and correction, in order. Corrections are recorded as new entries; earlier wrong claims are left in place. |
| `findings.md` | Per-stage digest of the journal (written 2026-12-17, Codex-verified then; later additions dated inline). |
| `pipeline.md` | Notes on the production pipeline. |
| `plan-*.md` | Each plan as written *before* the work, with Codex's verdict and the revisions adopted. |
| `codex-review-*.md` / `codex-review-*.json` | Codex's independent reviews (read-only runs) of plans, diffs and result claims. |
| `codex-prompt-*.md` | The exact prompts given to Codex for the episode-stage reviews. |
| `review-request-*.md` / `review-*.diff` | What was sent to Codex for a diff or results review. |
| `stage4-public-docs-draft.md` | Draft of the comic-repo docs change (applied locally there). |
| `figures/` | Label files (`*.jsonl`, with the labeller per row; the date is per row, per file name, or, for some early files such as `loop-trial3-human.jsonl`, only in the journal entry that produced them), tables (`*.md`) and sheets. Images are git-ignored. |

Who labelled what:
- Rows tagged `claude-visual (...)` are labels by the coding agent, not by a human.
- Anuj's own calls are in files or rows that say so, e.g. `*-anuj.jsonl`, and are quoted verbatim.
