#!/usr/bin/env bash
# 一次性准备：补齐抗原结构、精简设计配置、校验配置并确保模型权重齐备。
# 适用于沐曦 C550 上预装的 boltzgen 环境。
set -euo pipefail
source "$(dirname "$0")/env.sh"

# 1) 抗原 PD-L1 (7UXQ)：官方 pdl1.yaml 引用 7uxq.cif，但镜像未预置该文件
if [ ! -f /opt/boltzgen/example/fab_targets/7uxq.cif ]; then
  curl -sL --retry 3 -o /opt/boltzgen/example/fab_targets/7uxq.cif \
    https://files.rcsb.org/download/7UXQ.cif
  echo "[setup] downloaded 7uxq.cif from RCSB"
fi

# 2) 精简设计配置：PD-L1 chain A + 2 个 Fab 骨架（官方原版含 14 个骨架）
#    配置文件放在 fab_targets/ 目录，使相对路径解析与原版一致。
if [ ! -f /opt/boltzgen/example/fab_targets/pdl1_antibody_mini.yaml ]; then
  cat > /opt/boltzgen/example/fab_targets/pdl1_antibody_mini.yaml <<'YAMLEOF'
entities:
    - file:
        path: 7uxq.cif
        include:
            - chain:
                id: A
    - file:
        path:
            - ../fab_scaffolds/adalimumab.6cr1.yaml
            - ../fab_scaffolds/necitumumab.6b3s.yaml
YAMLEOF
  echo "[setup] wrote pdl1_antibody_mini.yaml"
fi

# 3) 模型权重：先走官方下载（会同时拉 moldata）；xet 接口 429 时禁用 xet 重试，
#    并逐个补齐 5 个 .ckpt（boltzgen1_diverse/adherence/ifold + boltz2_conf_final/aff）
cd /opt/boltzgen
boltzgen download all || true

SNAP_DIR=$(ls -d "${HF_HOME}"/hub/models--boltzgen--boltzgen-1/snapshots/* 2>/dev/null | head -1 || true)
if [ -z "${SNAP_DIR:-}" ]; then
  SNAP_DIR="${HF_HOME}/hub/models--boltzgen--boltzgen-1/snapshots/unknown"
  mkdir -p "$SNAP_DIR"
fi
for f in boltzgen1_diverse.ckpt boltzgen1_adherence.ckpt boltzgen1_ifold.ckpt \
         boltz2_conf_final.ckpt boltz2_aff.ckpt; do
  if [ ! -f "$SNAP_DIR/$f" ]; then
    echo "[setup] fetching missing weight $f via resolve URL"
    curl -sL --retry 3 -m 1800 -o "$SNAP_DIR/$f" \
      "https://hf-mirror.com/boltzgen/boltzgen-1/resolve/main/$f"
  fi
done

# 4) 校验配置（触发/检查 moldata 与输入结构解析）
boltzgen check example/fab_targets/pdl1_antibody_mini.yaml --output /data/check_mini
echo "SETUP_OK"
