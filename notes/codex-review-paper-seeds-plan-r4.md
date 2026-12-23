**PASS WITH NITS.** The exclusive lock covers both per-run writes and the entire index rebuild, closing the round 3 race. Each file is published atomically, and the current index matches all 30 run summaries. [Scorer](../eval/score.py:174)

Both shell scripts passed syntax checks. A zsh reproduction confirmed the queue records `run.py`’s exit `17` even when `grep` exits `1`. The read-only review did not rerun scoring or verify the live watcher. [Queue](../scripts/queue_paper_seeds.sh:30)

One documentation nit: the scorer docstring still says it appends to `eval/results.jsonl`. It rebuilds the file. [Docstring](../eval/score.py:18)