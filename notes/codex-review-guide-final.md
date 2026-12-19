# Verdict: FAIL

The rewritten guide is substantially improved, and the corrected experimental results hold up. However, the documented reproduction workflow still fails, and several companion files retain earlier errors.

I compared the working files against `notes/review-guide-restructure.diff`. **`README.md`, `notes/README.md` and `requirements.txt` are byte-identical to the versions previously reviewed.**

## 1. Outstanding findings from the original 20

| Original finding | Severity | Remaining issue |
|---|---|---|
| #5 | High | `docs/GUIDE.md:421–423` — The `OUT` assignment fails syntax checking in both Bash and Zsh. The quoted `EP` still contains literal placeholders. Furthermore, `studio.mjs init` creates an empty `panels` array, which fails exporter preflight. Require a populated, validated episode. |
| #7 | Medium | `requirements.txt:3–18` — Still missing `torchvision==0.29.2`. I reconfirmed its presence in all 330 freezes, versus 280 for `mlx-vlm`. The claim that every result used every listed version remains inaccurate. |
| #8 | Medium | `README.md:4`, `docs/GUIDE.md:56` — “Full telemetry” and “Every run” remain overly absolute. The guide otherwise qualifies review coverage appropriately. |
| #11 | Medium | `README.md:13` — “Best identity margin 0.349” remains misleading. A5 text-only scored 0.352 and Qwen scored 0.353. Say “A5 with references: 0.349.” |
| #13 | Medium | `README.md:18–21`, `docs/GUIDE.md:362` — The README omits candidate denominators and experimental limitations. “Beat every repaint” overstates removals, where 5/16 repaint candidates succeeded across 3/4 instructions. |
| #16 | Medium | `README.md:24–26` — Still omits FR 1 / TR 2 and claims tails land on speakers. All four tips stop short, within 0.03 panel widths. |
| #17 | Low | `docs/GUIDE.md:121,381,385` — The displayed rounded costs sum to $4.11, although the correct underlying total rounds to $4.12. Use $3.9728 + $0.1438 = $4.1166. The 35.5-minute elapsed interval includes the intervening labelling commit at 09:10:15. Only the 32.9-minute subprocess sum excludes that work. |
| #18 | Medium | `README.md:48–52` — Still implies all generated images and training data are backed up privately. Verified uploads cover LoRAs, configs and an evaluation snapshot. Git tracks ten reference PNGs. |
| #19 | Low | `docs/GUIDE.md:460` — The unresolved comparative verdict is correct. However, `notes/figures/007-blind-ab-anuj.jsonl:1` explicitly says attribution of “looked fine” to the sheet was assumed, unconfirmed. |
| #20 | Low | `scripts/README.md:5,50`, `notes/README.md:8,15` — The outpainting description still ends mid-word, entry commands remain largely absent, the digest date is stale, and row-level dates are not universal. |

**Resolved or acceptably qualified:** #1, #2, #3, #4, #6, #9, #10, #12, #14 and #15.

The A5 provenance correction is particularly well handled in the guide. The distinction between measured checkpoint performance and unproven causal attribution is now clear.

## 2. Additional errors and inconsistencies

- **Medium — `scripts/fetch.sh:16–21`** — An invalid `DPVD_PYTHON` leaves the include list empty, and execution continues to `hf download`. I reproduced the empty argument list without downloading anything. Abort if pattern extraction fails or returns zero patterns.
- **Medium — `notes/findings.md:10–11,47–50`** — The headline still credits caption truth with the improvement, contradicting the new correction further down.
- **Medium — `notes/findings.md:29,93,98`** — The digest retains the published-only crop description, the unqualified S2 judge count of 13/24, and the inaccurate description of the flip rule.
- **Low — `docs/GUIDE.md:164`** — “Dropped 98 audit-flagged images” implies the audit matched those images. Prefer “Dropped 98 images using the recorded audit mappings,” given the subsequent provenance correction.
- **Low — `docs/GUIDE.md:257`** — The exploratory qualification is good, but the smile control was weak because S2 already smiled.
- **Low — `docs/GUIDE.md:121`** — The cited ledger is excluded by `.gitignore:1`. Mark it as a local artifact for readers working from a checkout.

## 3. Verification that passed

- Relative `DPVD_COMIC_REPO` override passed actual Context r2 preflight for all four panels.
- All changed Python files parsed successfully. Both modified shell scripts passed Zsh syntax checks.
- All Python and shell scripts are represented in the script index.
- The corrected loop metrics, A2 row, pick validation, Stage 4 qualifications and Context proof status agree with the evidence.
- `git diff --check` passed.

**Recommendation:** Keep the restructure. Fix the executable setup example and synchronize the README, requirements and digest before publication. The experimental corrections themselves do not require another rewrite.

Read-only review completed. No repository or vault files were changed.