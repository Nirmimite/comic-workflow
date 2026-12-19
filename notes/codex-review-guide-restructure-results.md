**Verdict: AGREE WITH CHANGES.** The restructure is sound for the existing command-line workflow. The guide needs corrections before publication, including one newly discovered issue with the A5 training-data provenance.

**A. Path verification:** Your evidence is sufficient for the existing venv and sibling-repo workflow. I independently compared all nine old/new values, including `letter_page.FW`, verified all 43 original crop pixels, loaded both lettering fonts, checked the hookup re-export artifacts and recomputed clearance. The three research moves are exact renames. The portability exceptions below remain.

**B. Guide verification:** The principal evaluation tables, hookup counts, Context counts, training duration and proof status check out against the artifacts. The following findings qualify that conclusion.

## Numbered findings

1. **High — `docs/GUIDE.md:129–154,329` — A5 caption provenance is materially wrong.**  
   Comparing the training PNGs by SHA-256 against the approved manifest revealed **123/365 incorrect source mappings** in `data/captions-A4.jsonl`, inherited by A5. Identical cell filenames across teacher models caused source collisions.

   | A5 operation | Recorded | Used another image's audit |
   |---|---:|---:|
   | Dropped images | 98 | 34 |
   | View rewrites | 53 | 19 |

   Reapplying the same rules against the correct image mappings yields **95 drops and 49 view rewrites**, with 33 inclusion decisions changing. For example, `data/captions-A4.jsonl:74` associates a FLUX 3.1 image with Hunyuan's audit. Compare `data/manifest.jsonl:77` and `data/audit/vlm-anthropic--claude-haiku-5.5.jsonl:78,107`.

   The measured A5 scores remain valid for the checkpoint actually trained. The claim that accurate recaptioning caused the improvement is unproven. Correct the provenance and rerun before making that attribution.

2. **High — `scripts/paths.py:11`, `scripts/export_episode.py:55–60` — relative overrides break the exporter.**  
   I reproduced this with `DPVD_COMIC_REPO=../dev-panda-and-vibe-dragon`. Node resolves the relative studio path from the framework directory, duplicating the repo name. Default preflight passes. Resolve the override to an absolute path, preferably with `expanduser().resolve()`.

3. **Medium — `scripts/run.py:30`, `extract_crops.py:17`, `letter_page.py:38`, `make_layered.py:44`, `run_layer_chain.py:18`, `stage4_stale_review_test.py:18` — module-import regression.**  
   All six previously imported from the repo root and now fail with `ModuleNotFoundError: No module named 'paths'`. Direct script execution works. Support package-relative imports as well, or explicitly limit compatibility to direct script invocation. `export_episode.py` already inserts the scripts directory first.

4. **Medium — `scripts/README.md:4,119–122` — two active shell tools retain hard-coded interpreters.**  
   `scripts/fetch.sh:16` and `scripts/watch_results.sh:5` still use `~/.venvs/comic-workflow/bin/python`. These are active tools, separate from the historical queues. All nine intended Python locations are covered, but machine paths are not yet centralized across all active tools.

5. **High — `docs/GUIDE.md:353–386`, `README.md:31–37` — a fresh checkout cannot execute the documented workflow.**  
   Missing prerequisites include:
   - The private adapter at `train/loras/A5-step0001320.safetensors`, required by `make_panel.py:37,92–93`.
   - Node and installed framework dependencies. The successful hookup used `npm ci --ignore-scripts` inside `framework/`.
   - An initialized, valid `episode.json` beneath an allowed episode root.
   - Venv activation or absolute executable paths for `hf` and `trackio`.

   The placeholder paths containing angle brackets also require substitution before shell execution. Provide executable examples using shell variables.

6. **High — `docs/GUIDE.md:363–366` — “character-agnostic” is incorrect.**  
   Character names, triggers, prompts, identity references, verification questions and CLI choices are hard-coded. See `scripts/make_panel.py:37–38`, `scripts/judge.py:31–37`, `scripts/iterate.py:998`, `scripts/make_layered.py:50–54` and `eval/score.py:83–95`. Substituting characters requires code changes alongside new data and weights.

7. **Medium — `requirements.txt:3–18` — missing `torchvision==0.29.2`.**  
   It appears in **all 330 recorded environment freezes**, and the plan explicitly includes it. Its availability affects Transformers image preprocessing. All 15 listed pins match the current venv. `mlx-vlm` was absent from the first 50 freezes because it was installed later. Describe these as tested environment pins, with fresh-install reproducibility still unverified.

8. **Medium — `docs/GUIDE.md:27–39,52` — several absolute claims need narrowing.**  
   - Production panel generation and LoRA training ran locally. Teacher generation and the vision audit used OpenRouter.
   - Text-free is the generation objective. The model occasionally produced lettering, symbols and balloon fragments (`journal.md:510,617`).
   - The loop keeps a judge resident while switching image generators (`iterate.py:61–82`).
   - The roughly 25 images per character was a planning heuristic.
   - Independent review and telemetry were extensive, but the records do not establish universal coverage of every action.
   - The three research reports did not unanimously estimate months of sub-1B work. `docs/research/research-1.md:190` says multi-week R&D.

9. **Medium — `docs/GUIDE.md:94–106` — clarify baseline conditions.**  
   Both initial FLUX baselines ran under approximately **12–13 GB swap** (`journal.md:103`). The 9B run peaked at **23.17 GB**, approximately 23.2 GB, and was terminated by the background-job reaper under critical memory pressure after 3/20 images. Its date was December 13. FLUX 3 already achieved 8/8 without boxes. Boxes primarily improved Dragon's regional identity margin from **0.360 to 0.449**.

10. **Medium — `docs/GUIDE.md:111,126,129–131,152` — correct dataset descriptions.**  
    The 43 crops comprise **28 published-episode crops and 15 draft crops** from `seamless` and `apologise`. The 98 recorded drops comprise **89 OpenRouter cells and 9 local FLUX images**. The audit figures of 236/365 flagged and 140 single-character view mismatches check out. Its view and anatomy judgments were noisy (`journal.md:536–543,580–582`). `intake_cells.py` splits, cleans and preserves reviewed cells, with no content-deduplication implementation.

11. **Medium — `docs/GUIDE.md:141–155`, `README.md:13` — qualify “best identity” and restore A2.**  
    Correct A5 margins are **0.349 with refs and 0.352 text-only**. Qwen scored **0.353** on the earlier baseline. Describe A5 as the best tested LoRA checkpoint for single-character identity. A2 is missing from the planned A0–A5 history. Its short-prompt refs result was **0.326 / 1.00 / 0.511** for margin, placement and tone. A5 also changed evaluation prompts, so tone comparisons and causal conclusions need qualification (`journal.md:496–511,602`).

12. **Medium — `docs/GUIDE.md:178,192–207` — distinguish historical loop metrics from corrected comparisons.**  
    The printed trial 3/4 numbers match the original journal. The later ambiguity-excluded metrics differ:

    | Trial | Good accepted | Candidate precision | Candidate recall |
    |---|---:|---:|---:|
    | 3 | 18/31 | 28/30 | 28/43 |
    | 4 | 38/43 | 67/73 | 67/72 |
    | 5 | 45/52 | 78/86 | 78/87 |

    See `notes/figures/loop-trial{3,4,5}-metrics.md:3–10`. Trial 5 changed evaluation sets and guards, with 80/112 labels carried forward. It is not a controlled before/after comparison. Trials 1 and 2 are also absent from the planned history. MiniCPM parsed **39.5%** of responses, so “didn't parse” overstates its failure.

13. **Medium — `docs/GUIDE.md:219–232,330`, `README.md:16–21` — layered comparisons need denominators and limitations.**  
    The reported counts are correct. They cover two scenes, one agent labeller, one deterministic layer candidate versus four repaint candidates per instruction, and post-hoc fixes with partially unblinded relabelling. Repaint removals succeeded on at least one candidate in **3/4 instructions**. Layer removal also removes attached props. The judge's **13/24** applies to S2 alone. Across both scenes it passed **25/36** bad blend moves. Expression-detail results are exploratory, with four candidates per cell and a weak smile control. See `notes/figures/layers.md:67,126,151–156,208–210,289–308`.

14. **High — `docs/GUIDE.md:73,248–257` — pick rules and validation are incompletely described.**  
    - Selection uses the **first passing seed**, with no best-quality ranking (`make_layered.py:210–211`).
    - Flip requires **at least three negative margins and zero positive margins**, using ±0.01 thresholds.
    - Glasses calibration had one known negative. Logo calibration had five confirmed positives and one borderline case. Wings and clothing are diagnostic only.
    - The fit result **27/5/2/1** requires four mirrored relabels and the S10 correction, and excludes **one uncertain pass**. Raw labels give **22/10/2/1 plus one uncertain pass**.
    - Fresh-test **19/3/1/1** is correct. S14 actually **selected an unusable Dragon**. The gesture failure reached the composite.

    Source: `notes/plan-layered-pick-v3.md:45–51,61–94`. Include the earlier v2 validation result **18/4/6/7** for context.

15. **Medium — `docs/GUIDE.md:263–286,338` — Stage 4 claims need qualification.**  
    Preflight requires exactly **1024×1024** for `integrated-grid-v1` and checks supplied bbox tops ≥450. It cannot establish actual figure clearance beforehand. Hookup achieved 0 bubble pixels, but p3 retained an `above_balloon_line` warning. The stale-review test used **synthetic receipts**. Facing flips had already been exercised during S6 refitting. Finally, the p1 canon false-reject correction was made **against Codex's mistaken review**, reversing the attribution at line 338. See `notes/plan-stage4-hookup.md:96–98,116–132`.

16. **Medium — `docs/GUIDE.md:304–311,322–325`, `README.md:23–27` — Context results are numerically correct with these corrections.**  
    R1 needed shrinking on **p1 and p4 only**, with initial overlaps of **7,972 and 736 px** respectively. R2's speaker distances are:

    | Panel | Tip distance in panel widths | Bubble overlap |
    |---|---:|---:|
    | p1 | 0.0116 | 0 px |
    | p2 | 0.0135 | 0 px |
    | p3 | 0.0079 | 0 px |
    | p4 | 0.0129 | 0 px |

    All four are within tolerance. All have zero speaker `tail_px`, so the README should say “within 0.03 panel widths” instead of implying contact. Include **FR 1 / TR 2** alongside TA 29 / FA 0. Eight of 32 r2 green-source images are byte-identical to r1, limiting independence. The p4 Dragon also reaches the bottom edge. The proof and pending approval wording is correct.

17. **Medium — `docs/GUIDE.md:345–349` — correct cost and timing labels.**  
    OpenRouter generation was **$3.972783**, audit **$0.143811**, total **$4.116594**. The 97 GB versus 143 GB comparison concerns the four baseline download sets. A5's **8,608.9 s = 143.5 min**, 1,388 steps, and approximately 11 minutes per evaluation arm are correct. Context's **32.9 minutes** is summed subprocess wall time across 24 runs, including matte, compose and sheet operations. It excludes in-process picking and review. First start to last finish was **35 min 30 s**.

18. **Medium — `docs/GUIDE.md:375–386`, `README.md:48–52` — workflow and repository-content caveats.**  
    For the r2 two-shots, use `--chars panda --chars dragon` so both characters receive identity and guard checks. The label-sheet command creates images only. Labels must be recorded separately. Git tracks **10 reference PNGs**, manifests, captions, scores and label files. The verified private HF uploads cover LoRAs/configs and an evaluation snapshot. The evidence does not establish that every generated image and training dataset was uploaded.

19. **Medium — `docs/GUIDE.md:411` — the 007 blind comparison was prepared and shown.**  
    `runs/007-blind/blind-ab.png` and its key exist. `notes/figures/007-blind-ab-anuj.jsonl:1` records “looked fine” with explicitly uncertain attribution and no per-row preference. Correct status: **blind sheet produced, comparative verdict unresolved**. Batch 04 remains unrun.

20. **Low — `scripts/README.md:5,12,22,50–51,67,85,93–115`, `notes/README.md:7–15` — index quality and accuracy.**  
    Every script is indexed, but numerous descriptions are truncated mid-sentence and the planned entry commands are missing. Several label files lack row-level dates, including `loop-trial3-human.jsonl`. The findings digest also contains December 18 additions despite its December 17 heading. Correct the index descriptions accordingly.

**Recommendation:** Retain the restructure. Address findings 1, 2, 5, 6 and 14 before treating the guide as reproducible or publication-ready. Keep Context r2 explicitly provisional.

Read-only review completed. No repository or vault files were changed.