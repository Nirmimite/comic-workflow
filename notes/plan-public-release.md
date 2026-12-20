# Plan: cleanup, A6 retrain, generic code, public GitHub + HF release, Context text/size tweaks (2026-12-19)

Anuj's request (verbatim parts):
- "Yes we should do the cleanup of anything that is not needed or was temporary or stale. If it is relevant for the history, or for the blog, or for the journal, it is fine. Else remove it."
- "Create the repo inside the Nirmimit Nirmimiti org. This can be public also … The only thing or constraint is it should be generic enough, generalized enough, not very specific."
- "The data that was used for train and test can also be uploaded to Hugging Face. Same goes for the model. But make sure, for the security and vulnerability side of things, we are not checking in or committing anything which is private … Redrain AI."
- "the text was pretty big. It can be a little smaller. Character-wise the dragon should be a little bigger than the panda but again that is still fine. These folders can be deleted if not relevant."
- HF org: https://huggingface.co/nirmimite. GitHub org: `Nirmimite`.

Interpretation, to be stated to Anuj: "Redrain AI" is read as **"Retrain A5"**, which answers my question about retraining with the corrected caption mapping.

## Facts checked
- **GitHub.** `gh` can create repos in `Nirmimite`. `Nirmimite/comic-workflow` doesn't exist yet.
- **Hugging Face.** Uploads to `nirmimite` need a token with write access there.
  - The earlier dpvd repos are not visible to this token.
  - The journal says the uploads went to `<personal>/…`; findings and `stage_hf_eval.py` say `nirmimite/…`.
  - **So Anuj must add nirmimite write permission to the token himself.** I never handle tokens.
- **Secrets.** A scan of every blob in git history for OpenRouter, HF, GitHub, AWS and Slack keys, private-key headers and Google keys found none. Searching all history for emails, `secrets/`, `openrouter.txt` and vault paths found only `Bearer {key}` code lines, which read the key from the environment.
- **Commit metadata.** All 54 commits have the author `Anuj Sadani <<personal email>>`. A public push would expose that personal email.
- **Home paths.** 15 tracked files contain `~/...`: 7 train configs plus Codex review and plan notes. These paths are not secret.
- **A5 mapping.** All 123 mismatched records map to exactly **one** true source (sha256), and all 123 true sources have rows in the audit. A corrected rebuild is fully determined.
- **Font.** `integrated-grid-v1` hard-codes `fontSize=85` (`studio.mjs:173,230`). That size *is* the brand minimum: `minimumPreviewFontPx 16` at a 390 px preview gives 85/2048×390 = 16.2 px. The legacy formats use `minimumPreviewFontPx` directly.
- **Character size (Context r2, placed alpha).**
  - Dragon: top 0.47, head height about 0.21–0.22.
  - Panda: top 0.52–0.55, head height 0.19–0.21.
  - Both run off the bottom edge.
  - Dragon cannot grow upward, because the balloon zone ends at 0.43.
- **Licences.** FLUX.2 klein 4B and base 4B are Apache-2.0; our LoRA's base is base-4B. FLUX 3 Klein is "other" and gated, so we publish none of its weights.

## Work items, in order (GPU jobs one at a time)

### 1. Context: Panda smaller (GPU, about 5 min; done before training starts)
- Make Panda a little smaller in all four panels so Dragon reads bigger: `iterate.py --layers <manifest> --instruct "make the panda a little smaller" --chars panda --chars dragon --move-method auto`. That is a layer-exact 0.85 scale with the bottom fixed, run through `run.py`.
- Re-export with `export_episode.py --use p1=… … --no-generate`, which re-measures clearance. These are loop edits, so they are marked `needs_review`.
- Anuj's pick-sheet sign-off is still pending; nothing is approved.

### 2. A6 = A5 rules with the corrected caption sources (CPU, then about 2.4 h GPU in the background)
1. `scripts/fix_caption_sources.py`: writes `data/captions-A4-fixed.jsonl`. It is identical to `captions-A4.jsonl` except that `source` is corrected by sha256 match to the training PNG, and `source_recorded` is kept for the 123 corrected rows. It fails if any record has 0 or more than 1 candidate.
2. `build_data_A5.py` gains `--captions`, `--dst` and `--log`, with defaults equal to today's values, so A5 stays reproducible. A6 run: `--captions data/captions-A4-fixed.jsonl --dst train/data-A6 --log data/captions-A6.jsonl`.
   - Expected, from Codex's recount: 95 drops and 49 rewrites. I'll also report the files and kept counts.
   - Check: rebuilding A5 with the defaults into a scratch folder must reproduce `data/captions-A5.jsonl` byte-for-byte.
3. `train/configs/A6-flux2-base4b-recaptioned-fixed.json`: the A5 config with `data`/`output_path` pointing to A6. Everything else is identical: seed 42, LR 1e-4, rank 16, 4 epochs, 512, save every 220 steps.
   - Steps = 4 × files.
   - Evaluate at step 1320 for parity with A5, with the same `gen_batch` flags (short3, class nouns, refs and no refs), then `score.py`.
   - `queue_stage3_A6.sh` is modelled on the A5 queue.
4. Results go to the journal, findings and guide. They settle the causal question only as far as one seed can.

### 3. While A6 trains: CPU-only work
**a. Generic code: a "cast" file.**
- New `cast/dpvd.yaml` holds everything about the characters: ids, display names, trigger plus class noun, the style token, the LOCATE description, canon yes/no questions with the expected answer, anatomy flag prefixes, pose references, and the identity references (still from `data/coverage.yaml`).
- `scripts/cast.py` loads it from `DPVD_CAST` (default `cast/dpvd.yaml`).
- These spots switch to the cast:
  - `make_panel.py:38,51`
  - `make_layered.py:50-53,316,399`
  - `iterate.py:37-47,562,636,998` (CLI choices come from the cast)
  - `judge.py:31-37,102,202-203`
  - `eval/score.py:83,92,117,134-135` (per-character loop; for 2 characters, "other" means the other one)
- `judge.py:231-235` (the agreement fields of the dataset audit schema) stays as experiment code, with that stated in the docstring.
- **Behaviour must be identical.** `tests/test_cast.py` asserts that every string the cast generates equals a frozen copy of today's literals: TRIG, NAME, POSE_REFS, ANATOMY, LOCATE, CANON_Q, the iterate caption join, and the choices. Then rerun:
  - the hookup re-export, which must be byte-identical;
  - `make_layered --steps check` on context-r2;
  - `stage4_stale_review_test.py`;
  - `py_compile`.
- The guide's "not a drop-in tool" section becomes "how to use your own characters": write a cast file, cut refs, train a LoRA.

**b. Comic repo (public; local commit only, no push until Anuj says).**
- `integrated-grid-v1` font becomes configurable: `brand.json` `integratedFontPx`, defaulting to 85 in code when absent. Set it to **72**: 85 × 0.85, the same "a little smaller" factor the editor uses. That gives 13.7 px at a 390 px preview, below the 16 px rule.
  - `minimumPreviewFontPx` itself is unchanged, because legacy formats compute their size from it.
  - The `studio.mjs:170` comment, `docs/architecture.md:69` and `production-pipeline.md:31` say 85/16 px; update them to name the new setting and its preview size.
- Context `episode.json`: shrink the balloons to fit 72 px text (re-measure the wraps with the real `wrap()`), then re-validate and re-render the proof.
- If `episode.json` changes, the story-onward receipts go stale: redo the Codex story and art_plan passes.
- Commit with the asadani noreply identity and no trailers.

**c. Cleanup.** Anything recoverable goes to the macOS Trash (`~/.Trash`), not `rm`, except `git gc` and the partial downloads.
- Delete outright:
  - `git gc --prune=now` (Anuj said yes). This permanently drops 7.1 GiB of unreachable objects; reachable history is untouched.
  - The three `runs/stage4/episodes/*pathtest*` test folders (Anuj said they can go).
  - 6 `*.incomplete` partial downloads in the HF cache.
- To Trash:
  - `train/out-smoke`.
  - `train/out-A0..A4` checkpoint folders (about 10 GB). First, `train_loss.py` extracts each run's loss curve into its run folder, if it isn't there already. The LoRAs we evaluated stay in `train/loras/`, and A5's checkpoints are kept for comparison with A6.
  - `train/data-A0..A3`: superseded builds whose captions are kept in `data/captions-*.jsonl`. **Kept:** data-A4 (source for A5/A6), data-A5, data-A6.
  - `runs/hf-eval-staging`: re-staged from source for the nirmimite upload, then trashed.
- HF cache, for models out of scope for this project:
  - Qwen-Image-2.1;
  - FLUX.2-klein-9B;
  - Qwen3-VL-2B;
  - InternVL3.5-1B;
  - MiniCPM, if present.

  These are removed with `hf cache` delete. They can be re-downloaded, and other projects' models are not touched.
- **Kept**, as history, blog or journal material:
  - `runs/*` run records (telemetry);
  - `notes/figures`;
  - `data/incoming` (the teacher cells, needed for the dataset release);
  - `data/refs`;
  - the queue scripts.

**d. Privacy and security before the public push.**
- Rewrite the author and committer on all commits to `asadani <61734069+asadani@users.noreply.github.com>` with `git filter-branch --env-filter`. The repo has never been pushed. First, keep a backup bundle outside the repo, in the scratchpad.
- Set the repo-local `user.name`/`user.email` to that noreply identity for future commits. The comic-workflow commit trailer stays.
- **New and changed files:**
  - `LICENSE`: Apache-2.0 for the code.
  - `.gitignore`: check it keeps out `.env`, ledgers, `data/incoming`, `train/`, `runs/` and images.
  - `SECURITY.md`: one line on how keys are read (environment only).
- Scrub `~/...` from the 7 train configs at HEAD: use `${REPO}`-relative paths if mflux accepts relative ones; otherwise, a note. History keeps them; they aren't secret.
- Re-run the secret and personal-data scan on the rewritten history.
- Codex does an independent read-only privacy review of the tree and history before the push.
- Then `gh repo create Nirmimite/comic-workflow --public`, push `main`, and set the description.

**e. HF release (blocked until the token has nirmimite write access).**
- `nirmimite/dpvd-lora` (model): A5 and A6 LoRAs, configs, model card.
  - The card covers: base `FLUX.2-klein-base-4B` (Apache-2.0); usage with the distilled 4B; triggers; eval numbers with caveats; the A5 provenance note; training-data provenance, including teacher providers and their terms.
- `nirmimite/dpvd-dataset` (dataset): the A6 training set (images plus captions), A4/A5/A6 caption files, source provenance per image, the audit file, and a card.
  - Licence: CC-BY-4.0 for Anuj's comic crops. The teacher-generated images are listed by provider, with a note that the providers' output terms apply.
- `nirmimite/dpvd-eval` (dataset): re-staged eval set (`stage_hf_eval.py`), with its README.
- **Visibility (updated 2026-12-20):** uploaded **private** into the existing nirmimite repos (plus a new dpvd-dataset). Making them public is Anuj's pending decision, after the providers' output terms (notably Hunyuan's) were put to him.
- Every upload is verified by size and sha256 against a manifest, as in the eval upload.

### 4. After A6
- Run the A6 eval.
- Update the guide, README, findings and journal; regenerate the scripts index.
- Final Codex review of the diff and release.
- Commit and push.
- Report to Anuj, with the proof render (smaller text, smaller Panda) and the A5-vs-A6 table.

## Decisions for Anuj, flagged with my default and not blocking
- Font 72 px (13.7 px on a phone, below the old 16 px rule). He can say 75 or 78 instead.
- Licences: Apache-2.0 for code and LoRA, CC-BY-4.0 for his crops.
- Token scope: he must add nirmimite write himself.

## Codex: please review
Safety of the history rewrite and the cleanup list (is anything there history, blog or journal-relevant?); the A6 build and its parity checks; whether the cast refactor's equality tests are enough to claim identical behaviour; the font approach versus the brand rule; release licensing and provenance wording; anything private I missed.
