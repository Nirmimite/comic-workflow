#!/bin/zsh
# Run A6 (2026-12-19): A5's rules on corrected caption sources (scripts/fix_caption_sources.py; 123/365 records had
# named a same-named Hunyuan cell; A4 prop captions recomputed on true sources: 35 changed). data-A6: 95 dropped, 49 views rewritten, class nouns; 350 files, 4 epochs = 1400
# steps; eval @1320 short3, same flags as A5. One GPU job at a time.
cd "${0:A:h}/.."
PY=~/.venvs/comic-workflow/bin/python
while pgrep -f 'gen_batch|mflux-train|preview_guidance_probe|queue_stage3_A5' >/dev/null; do sleep 60; done
~/.venvs/comic-workflow/bin/python scripts/licence_gate.py --train-config train/configs/A6-flux2-base4b-recaptioned-fixed.json || exit 1  # licence gate before outputs are deleted
rm -rf train/out-A6
( sleep 90; R=$(/bin/ls -d runs/*train-A6-* | tail -1); $PY scripts/train_loss.py $R train/out-A6 --follow ) &
for attempt in 1 2; do
  $PY scripts/run.py --project dpvd-lora --group runA --name train-A6-flux2-base4b-recapfix350-512-r16 \
    --tag model=flux2-klein-base-4b --tag q=8 --tag res=512 --tag rank=16 --tag steps=1400 --tag data=recapfix-350-viewfix-classnouns \
    --watch-dir train/out-A6 --stall-timeout 900 \
    --note "Run A6: A5 rules on corrected caption sources + A4 prop captions recomputed (350 files)" \
    -- ~/.venvs/comic-workflow/bin/mflux-train --config train/configs/A6-flux2-base4b-recaptioned-fixed.json --mlx-cache-limit-gb 8
  code=$?; echo "[A6] train attempt $attempt exit=$code"
  (( code == 0 )) && [[ -f train/out-A6/checkpoints/0001400_checkpoint.zip ]] && break
done
wait
# Codex 2026-12-19: report only a completed run (exit 0 and the final step-1400 checkpoint), not just step 1320.
(( code == 0 )) && [[ -f train/out-A6/checkpoints/0001400_checkpoint.zip ]] || { echo "[A6] training did not complete (exit=$code)"; exit 1; }
R=$(/bin/ls -d runs/*train-A6-* | tail -1)
/bin/cp -f train/configs/A6-flux2-base4b-recaptioned-fixed.json data/manifest.jsonl data/captions-A6.jsonl data/captions-A4-fixed.jsonl $R/; /bin/cp -Rf train/out-A6/preview $R/ 2>/dev/null
STEP=0001320; CK=train/out-A6/checkpoints/${STEP}_checkpoint.zip; LORA=train/loras/A6-step$STEP.safetensors
[[ -f $CK ]] || { echo "[A6] no step-1320 checkpoint"; exit 1; }
unzip -p $CK "${STEP}_adapter.safetensors" > $LORA; [[ -s $LORA ]] || { echo "[A6] extract failed"; exit 1; }
for L in A6; do for mode in norefs refs; do
  extra=(); [[ $mode == norefs ]] && extra=(--refs-per-char-zero)
  for attempt in 1 2; do
    $PY scripts/run.py --project dpvd-lora --group runA-eval-short --watch-dir '{run_dir}/out' \
      --name $L-step$STEP-flux2-4b-q8-short3-$mode --tag lora=$L-step$STEP --tag mode=$mode --tag prompt=short3 \
      --note "$L@1320, eval set, short prompt with class nouns, $mode" \
      -- $PY scripts/gen_batch.py --model flux2-4b -q 8 --lora train/loras/$L-step$STEP.safetensors --short-prompt --class-nouns $extra --out '{run_dir}/out'
    code=$?; echo "[A6q] $L $mode attempt $attempt exit=$code"; (( code == 0 )) && break
  done
  E=$(/bin/ls -d runs/*$L-step$STEP-flux2-4b-q8-short3-$mode | tail -1)
  A5E=$(/bin/ls -d runs/*A5-step$STEP-flux2-4b-q8-short3-$mode | tail -1)
  # Codex 2026-12-19: the exact scenario x seed set A5 produced, each PNG with its JSON sidecar
  diff <(cd $A5E/out && /bin/ls *.png *.json | sort) <(cd $E/out && /bin/ls *.png *.json | sort) >/dev/null \
    || { echo "[A6q] $mode eval incomplete: exit=$code, files differ from A5's set"; exit 1; }
  (( code == 0 )) || { echo "[A6q] $mode eval exit=$code"; exit 1; }
  nice $PY eval/score.py $E > $E/score.log 2>&1 || { echo "[A6q] $mode score failed (see $E/score.log)"; exit 1; }
  R=$(grep -c . $E/scores.jsonl); (( R == 32 )) || { echo "[A6q] $mode scores.jsonl has $R rows, want 32"; exit 1; }
  tail -1 $E/score.log
done; done
echo "[A6] all done"
