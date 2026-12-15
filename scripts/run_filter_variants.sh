#!/usr/bin/env bash
# 筛选策略对照：在基线运行副本上仅重跑 filtering 步骤（CPU-only，每个约 25s）。
# 需要基线运行目录（默认 /data/antibody_work/runs/full）已存在。
# 每个变体写入 /data/antibody_work/runs/<name>/final_ranked_designs/。
set -uo pipefail
source "$(dirname "$0")/env.sh"

BASE=${BASE:-/data/antibody_work/runs/full}

run_variant () {
  name="$1"; shift
  RUN="/data/antibody_work/runs/$name"
  rm -rf "$RUN"
  cp -a "$BASE" "$RUN"
  rm -rf "$RUN/final_ranked_designs"
  echo "START $name $(date '+%F %T')" > "$RUN/filter.log"
  START=$(date +%s)
  cd /opt/boltzgen
  boltzgen run example/fab_targets/pdl1_antibody_mini.yaml \
    --protocol antibody-anything --output "$RUN" \
    --steps filtering --devices 1 --use_kernels false "$@" >> "$RUN/filter.log" 2>&1
  rc=$?
  echo "END $name RC=$rc ELAPSED=$(( $(date +%s)-START ))s $(date '+%F %T')" >> "$RUN/filter.log"
  echo "=== $name rc=$rc ==="
  tail -c 400 "$RUN/filter.log" | tr '\r' '\n' | tail -3
}

# S1 质量-多样性权衡（alpha=0.5）
run_variant filter_alpha05 --budget 6 --alpha 0.5
# S2 纯多样性极端（alpha=1.0）
run_variant filter_alpha1  --budget 6 --alpha 1.0
# S3 界面指标强化（把氢键/盐桥/ΔSASA 的逆重要性权重减半 => 这些指标排名加权翻倍）
run_variant filter_interface --budget 6 --alpha 0.001 \
  --metrics_override plip_hbonds_refolded=0.5 delta_sasa_refolded=0.5 plip_saltbridge_refolded=0.5
# S4 更严格的预算（budget=3）
run_variant filter_budget3  --budget 3 --alpha 0.001
# S5 更宽松的预算（budget=12）
run_variant filter_budget12 --budget 12 --alpha 0.001
echo ALL_FILTERS_DONE
