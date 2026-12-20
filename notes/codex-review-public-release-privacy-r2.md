**BLOCK** for `8e0ba85792045456c1e11a38bfac07a0835f489f`. The rewrite removed the release diff snapshots and the original token label, but it still exposes private account details in notes and commit messages.

| Finding | First reachable location |
|---|---|
| **Hugging Face token scope and account association.** The journal records the token’s exact scope, ties it to the personal HF account, and describes its gated-model access. | `34e3ec3011fb:notes/journal.md`, lines 31 and 44–47 |
| **GitHub organization privileges.** The earlier release review records an org role. The release plan also retains the HF token’s organization write-access status and the personal namespace. | `8edad817656d:notes/codex-review-public-release.md`, line 7, and `8edad817656d:notes/plan-public-release.md`, lines 13–17 |
| **Private Hugging Face repository identifiers.** The personal-namespace LoRA and eval repo names survive in the journal, findings, staging script, review material, and two commit messages. | `12c58e667709:notes/journal.md`, `8e0e67a9799d:notes/findings.md`, `79832d6eb8d9:scripts/stage_hf_eval.py` and its commit message, `7cef96ab8f89` commit message, and `da7101a3324a:notes/plan-guide-restructure.md` and `notes/review-guide-restructure-r2.diff` |

I checked all **57 reachable commits and 473 unique blobs**. The tip tree matches the working repo’s `HEAD`. The scan found no credential values, private keys, personal email addresses, phone numbers, street addresses, or named absolute home paths. Home-relative setup paths remain, including the cleanup directory in `8edad817656d:notes/journal.md`. The only binaries are the ten reference PNGs introduced in `34e3ec3011fb:data/refs/`. They contain no ancillary metadata chunks or trailing bytes.

I treated the tracked data records, unpublished Context material, and Stage 4 draft as approved. All 57 author and committer records use the GitHub noreply identity. The approved `Claude-Session` trailer publishes the same session identifier in every commit, which lets readers correlate those commits. I found no evidence of exposure beyond the identifier and that correlation. I did not open the URL or independently test its access controls.

Clear the account details from the reachable file versions **and** the two commit messages, then recheck the replacement ref. The audit was read-only.