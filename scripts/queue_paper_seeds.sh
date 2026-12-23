#!/bin/zsh
# Paper seeds (2026-12-23): widen the A4/A5/A6 LoRA comparison from 2 seeds to 7 on the same 16-scenario eval set.
# Every arm is generated fresh with seeds 1 2 3 4 5 7 42 (16 x 7 = 112 images), so nothing is pooled across dates;
# the 2026-12-14 / 2026-12-20 images for seeds 7 and 42 become the determinism check (scripts/compare_runs.py).
# Arms (FLUX.2 klein 4B q8, LoRA step 1320, cast default eval set):
#   A4, A5, A6 x {refs, norefs}, short3 prompts (--short-prompt --class-nouns)
#   no LoRA, refs, short3 prompts      (same-prompt control: isolates the LoRA)
#   no LoRA, refs, long canon prompt   (the Stage 1 reference-only workflow)
# One GPU job at a time; run.py records telemetry (Trackio project dpvd-paper); eval/score.py scores each run.
# A run counts only if its out/ has exactly the 112 expected (scenario, seed) images and scores.jsonl has 112 rows.
set -o pipefail
export COMIC_CAST=casts/dpvd   # pinned for this sweep
cd "${0:A:h}/.."
PY=~/.venvs/comic-workflow/bin/python
STEP=0001320
SEEDS=(1 2 3 4 5 7 42)
LOG=runs/queue-paper-seeds.log
while pgrep -f 'gen_batch|mflux-train|make_layered|iterate.py' >/dev/null; do sleep 60; done

# LoRA checkpoint and reference content, recorded once for the report
{ echo "# $(date '+%F %T') paper-seeds inputs (COMIC_CAST=$COMIC_CAST)"
  shasum -a 256 train/loras/A{4,5,6}-step$STEP.safetensors data/refs/*.png eval/prompts.yaml casts/dpvd/cast.yaml casts/dpvd/checklist.py data/coverage.yaml scripts/gen_batch.py scripts/cast.py; } >> $LOG \
  || { echo "[paper] FAIL: input hash manifest"; exit 1; }

gen() {  # gen <name> <note> <gen_batch args...>; exits the queue if the run is incomplete
  local name=$1 note=$2; shift 2
  local dir="" code out
  for attempt in 1 2; do
    out=$(mktemp -t paper-run)
    $PY scripts/run.py --project dpvd-paper --group seeds --watch-dir '{run_dir}/out' --name $name --note "$note" \
      -- $PY scripts/gen_batch.py --model flux2-4b -q 8 "$@" --seeds $SEEDS --out '{run_dir}/out' 2>&1 | tee $out | grep -E '^\[run.py\]'
    code=${pipestatus[1]}   # run.py's own exit status
    dir=$(grep -E '^\[run.py\] done exit=0 .* -> ' $out | tail -1 | sed 's/.* -> //')
    rm -f $out
    echo "[paper] $name attempt $attempt exit=$code dir=${dir:-none}" | tee -a $LOG
    (( code == 0 )) && [[ -n $dir && -d $dir ]] && break
    dir=""
  done
  [[ -n $dir ]] || { echo "[paper] FAIL $name: no successful run" | tee -a $LOG; exit 1; }
  $PY eval/score.py $dir > $dir/score.log 2>&1 || { echo "[paper] FAIL $name: score.py failed" | tee -a $LOG; exit 1; }
  $PY scripts/check_paper_run.py $dir --seeds $SEEDS --n-scenarios 16 2>&1 | tee -a $LOG || { echo "[paper] FAIL $name: incomplete" | tee -a $LOG; exit 1; }
}

for L in A5 A6 A4; do for mode in refs norefs; do
  extra=(); [[ $mode == norefs ]] && extra=(--refs-per-char-zero)
  gen paper-$L-step$STEP-short3-$mode-s7 "$L@1320 eval set, 7 seeds, short3, $mode" \
    --lora train/loras/$L-step$STEP.safetensors --short-prompt --class-nouns $extra
done; done

gen paper-nolora-short3-refs-s7 "no LoRA, refs, short3 prompt (same-prompt control for the LoRA arms), 7 seeds" \
  --short-prompt --class-nouns
gen paper-nolora-long-refs-s7 "no LoRA, refs, long canon prompt (Stage 1 workflow), 7 seeds"

echo "[paper] all done $(date '+%F %T')" | tee -a $LOG
