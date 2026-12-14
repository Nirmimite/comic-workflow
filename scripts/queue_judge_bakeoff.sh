#!/bin/zsh
# Local judge bake-off: same calibration set for every candidate VLM (smallest first). Waits for the GPU and for each
# model's download. Results: data/judge/<model>.summary.json; table built by scripts/judge_table.py.
cd "${0:A:h}/.."
PY=~/.venvs/comic-workflow/bin/python
for m in InternVL3_5-1B-4bit Qwen3-VL-2B-Instruct-4bit MiniCPM-V-4.6-4bit Qwen3-VL-4B-Instruct-4bit Qwen3-VL-8B-Instruct-4bit; do
  until $PY -c "from huggingface_hub import snapshot_download as s; s('mlx-community/$m', local_files_only=True)" >/dev/null 2>&1; do sleep 30; done
  while pgrep -f 'mflux-train|gen_batch|make_panel|outpaint_panel|iterate.py' >/dev/null; do sleep 30; done
  $PY scripts/run.py --project dpvd-judge --group bakeoff --name judge-$m --note "local judge calibration vs cloud audit labels, n=25/set" \
    -- $PY scripts/judge.py calibrate --model mlx-community/$m --n 25 || echo "[bakeoff] $m failed"
done
echo "[bakeoff] all done"
