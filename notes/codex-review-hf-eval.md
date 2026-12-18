OK TO UPLOAD

1. The upload path creates the dataset with `private=True`, checks `info.private` before uploading, and passes `private=True` to `upload_large_folder`. The installed method signature accepts that argument. No Hugging Face API was called.
2. The staged text-file scan found no secret or token matches.
3. Every locally existing image path found in `notes/figures/*.jsonl` is present in staging. All 1,044 manifest paths also exist there.
4. The README’s provenance claims match the labels: `claude-visual` entries are identified as Claude labels, with blinding qualifications in their labeller fields; the Anuj files record his sheet-level wording and scope.