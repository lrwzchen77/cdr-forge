#!/usr/bin/env bash
# LLM filter-strategy selection pilot: 3 candidate pools x 9 filtering strategies (budget=6)
set -uo pipefail
export HOME=${HOME:-/root}
export MACA_PATH=${MACA_PATH:-/opt/maca}
export MACA_CLANG_PATH=/opt/maca/mxgpu_llvm/bin
export PATH=/opt/conda/bin:/opt/conda/condabin:/opt/maca/mxgpu_llvm/bin:/opt/maca/ompi/bin:/opt/maca/ucx/bin:/opt/mxdriver/bin:$PATH
export LD_LIBRARY_PATH=/opt/maca/lib:/opt/maca/ompi/lib:/opt/maca/ucx/lib:/opt/mxdriver/lib:${LD_LIBRARY_PATH:-}
export LIBRARY_PATH=/opt/mxdriver/lib:${LIBRARY_PATH:-}
export TORCH_ALLOW_DYNAMO_ERROR=1
export HF_ENDPOINT=${HF_ENDPOINT:-https://hf-mirror.com}
export HF_HOME=${HF_HOME:-/data/huggingface_home}

OUT=/data/antibody_work/llm_filter
mkdir -p "$OUT"
JOBS_FILE="$OUT/jobs.txt"
: > "$JOBS_FILE"

for pair in "base:/data/antibody_work/runs/full" "steps50:/data/antibody_work/runs/steps50" "steps200:/data/antibody_work/runs/steps200"; do
  pool=${pair%%:*}; base=${pair#*:}
  for alpha in 0.001 0.5 1.0; do
    for w in 1 0.5 0.25; do
      echo "$pool|$base|a${alpha}_w${w}|$alpha|$w" >> "$JOBS_FILE"
    done
  done
done

run_one() {
  pool="$1"; base="$2"; name="$3"; alpha="$4"; w="$5"
  RUN="$OUT/${pool}_${name}"
  rm -rf "$RUN"
  mkdir -p "$RUN"
  cp -a "$base/." "$RUN/"
  rm -rf "$RUN/final_ranked_designs"
  log="$RUN/filter.log"
  echo "START $pool $name alpha=$alpha w=$w $(date '+%F %T')" > "$log"
  START=$(date +%s)
  cd /opt/boltzgen
  extra=()
  if [ "$w" != "1" ]; then
    extra=(--metrics_override plip_hbonds_refolded=$w delta_sasa_refolded=$w plip_saltbridge_refolded=$w)
  fi
  boltzgen run example/fab_targets/pdl1_antibody_mini.yaml \
    --protocol antibody-anything --output "$RUN" \
    --steps filtering --devices 1 --use_kernels false \
    --budget 6 --alpha "$alpha" "${extra[@]}" >> "$log" 2>&1
  rc=$?
  echo "END $pool $name RC=$rc ELAPSED=$(( $(date +%s)-START ))s $(date '+%F %T')" >> "$log"
}

INDEX=0
while IFS='|' read -r pool base name alpha w; do
  run_one "$pool" "$base" "$name" "$alpha" "$w" &
  INDEX=$((INDEX+1))
  if [ $((INDEX % 3)) -eq 0 ]; then
    wait
  fi
done < "$JOBS_FILE"
wait
echo "ALL_LLM_FILTERS_DONE $(date '+%F %T')" > "$OUT/DONE"
