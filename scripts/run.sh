#!/usr/bin/env bash
# 抗体设计完整流水线（5 步：design -> inverse_folding -> folding -> analysis -> filtering）
# 用法：
#   N_DESIGNS=16 BUDGET=6 STEPS=50 bash scripts/run.sh /data/antibody_work/runs/full
#   N_DESIGNS=8  BUDGET=6 STEPS=200 bash scripts/run.sh /data/antibody_work/runs/steps200
# 说明：
#   --use_kernels false 规避国产卡不支持的融合三角算子（cuequivariance ops）；
#   采样步数通过 --config design sampling_steps=STEPS 降低以适配计算预算。
set -uo pipefail
source "$(dirname "$0")/env.sh"

RUN=${1:-/data/antibody_work/runs/full}
N_DESIGNS=${N_DESIGNS:-16}
BUDGET=${BUDGET:-6}
STEPS=${STEPS:-50}
mkdir -p "$RUN"
echo "START $(date '+%F %T') RUN=$(basename "$RUN") N=${N_DESIGNS} STEPS=${STEPS} BUDGET=${BUDGET}" | tee "$RUN/run.log"

START_TS=$(date +%s)
cd /opt/boltzgen
boltzgen run example/fab_targets/pdl1_antibody_mini.yaml \
  --protocol antibody-anything \
  --output "$RUN" \
  --num_designs "$N_DESIGNS" --budget "$BUDGET" --devices 1 \
  --use_kernels false \
  --config design sampling_steps="$STEPS" diffusion_samples=1 \
  >> "$RUN/run.log" 2>&1
RC=$?
END_TS=$(date +%s)
echo "END $(date '+%F %T') RC=$RC ELAPSED=$((END_TS-START_TS))s" | tee -a "$RUN/run.log"
exit $RC
