#!/bin/zsh
# Batch-05 teacher data (OpenRouter, ledger cap $5 total, approved by Anuj 2026-12-13), then cut into cells for review.
cd "${0:A:h}/.."
PY=~/.venvs/comic-workflow/bin/python
$PY scripts/run.py --project dpvd-data --group batch05 --name openrouter-batch05-sheets --no-xet \
  --note "batch-05: 24 themed sheets x (Nano Banana 3, Hunyuan 3.5); cap \$5 total" \
  -- $PY scripts/openrouter_gen.py --pack data/prompts/openrouter/batch-05-sheets.jsonl \
     --models google/gemini-nano-banana-3 tencent/hy-image-v3.5-preview --budget 5.0
echo "[b05] sheets exit=$?"
$PY scripts/run.py --project dpvd-data --group batch05 --name openrouter-batch05-duos --no-xet \
  --note "batch-05: 12 two-shots, Nano Banana 3; cap \$5 total" \
  -- $PY scripts/openrouter_gen.py --pack data/prompts/openrouter/batch-05-duos.jsonl \
     --models google/gemini-nano-banana-3 --budget 5.0
echo "[b05] duos exit=$?"
$PY scripts/intake_cells.py
echo "[b05] done"
