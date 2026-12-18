## AGREE WITH CHANGES

The diff contains no private paths, model names, private repo names, or personal data. It follows the draft’s intended change and Anuj’s decision: the user signs off on every pick sheet, and the Visual reviewer quotes that verdict while reviewing the other items.

That workflow does not conflict with the repo’s independence rules. User sign-off is separate from the artwork review receipt; the receipt still needs the independent Visual reviewer identity and evidence. The docs should keep clear that the user’s verdict is evidence the reviewer records, not a substitute for independent review.

Please make these accuracy changes before merging:

- **Pick sheets are conditional in the bridge exporter.** `export_episode.py` always writes provenance for an exported panel, but copies `art/<id>.pick-sheet.png` only if a source `pick-sheet.png` exists. Change statements that each panel “carries” a pick sheet or that the tool always writes one to say it is copied when available, and that a missing sheet blocks the pass.
- **The blocking rule is orchestration guidance, not an implemented pipeline check.** The current validator checks receipt identity, evidence coverage, and artifact hashes; it does not check for a user verdict or enforce the pick-sheet rule. Phrase “blocks the artwork pass” as a review requirement, consistent with the docs’ note that code cannot verify inspection or judgment.
- **Keep receipt freshness claims scoped to declared artifacts.** The hash check stales the receipt when declared art or provenance artifacts change. The pick sheet must also be declared as an artwork artifact for its changes to stale the receipt.

**AGREE WITH CHANGES**: clarify conditional pick-sheet output and distinguish human review requirements from automated checks.