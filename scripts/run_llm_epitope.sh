#!/usr/bin/env bash
# LLM-guided design pilot: PD-L1 epitope-constrained antibody CDR design
set -uo pipefail
export HOME=${HOME:-/root}
export MACA_PATH=${MACA_PATH:-/opt/maca}
export MACA_CLANG_PATH=/opt/maca/mxgpu_llvm/bin
export PATH=/opt/conda/bin:/opt/conda/condabin:/opt/maca/mxgpu_llvm/bin:/opt/maca/ompi/bin:/opt/maca/ucx/bin:/opt/mxdriver/bin:$PATH
export LD_LIBRARY_PATH=/opt/maca/lib:/opt/maca/ompi/lib:/opt/maca/ucx/lib:/opt/mxdriver/lib:${LD_LIBRARY_PATH:-}
export LIBRARY_PATH=/opt/mxdriver/lib:${LIBRARY_PATH:-}
export TORCH_ALLOW_TF32_CUBLAS_OVERRIDE=1
export HF_ENDPOINT=${HF_ENDPOINT:-https://hf-mirror.com}
export HF_HOME=${HF_HOME:-/data/huggingface_home}

RUN=/data/antibody_work/runs/llm_epitope50
rm -rf "$RUN"
mkdir -p "$RUN"
echo "START $(date '+%F %T') RUN=llm_epitope50 N=8 STEPS=50 BUDGET=6 SPEC=pdl1_llm_epitope.yaml" | tee "$RUN/run.log"
START_TS=$(date +%s)
cd /opt/boltzgen
boltzgen run example/fab_targets/pdl1_llm_epitope.yaml \
  --protocol antibody-anything \
  --output "$RUN" \
  --num_designs 8 --budget 6 --devices 1 \
  --use_kernels false \
  --config design sampling_steps=50 diffusion_samples=1 \
  >> "$RUN/run.log" 2>&1
RC=$?
END_TS=$(date +%s)
echo "END $(date '+%F %T') RC=$RC ELAPSED=$((END_TS-START_TS))s" | tee -a "$RUN/run.log"
