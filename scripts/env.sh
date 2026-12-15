#!/usr/bin/env bash
# C550 运行环境（非交互 shell 需显式加载，否则 torch 报 libmpi.so.40 缺失）
export HOME=${HOME:-/root}
export MACA_PATH=${MACA_PATH:-/opt/maca}
export MACA_CLANG_PATH=/opt/maca/mxgpu_llvm/bin
export PATH=/opt/conda/bin:/opt/conda/condabin:/opt/maca/mxgpu_llvm/bin:/opt/maca/ompi/bin:/opt/maca/ucx/bin:/opt/mxdriver/bin:$PATH
export LD_LIBRARY_PATH=/opt/maca/lib:/opt/maca/ompi/lib:/opt/maca/ucx/lib:/opt/mxdriver/lib:${LD_LIBRARY_PATH:-}
export LIBRARY_PATH=/opt/mxdriver/lib:${LIBRARY_PATH:-}
export TORCH_ALLOW_TF32_CUBLAS_OVERRIDE=1
export HF_ENDPOINT=${HF_ENDPOINT:-https://hf-mirror.com}
export HF_HOME=${HF_HOME:-/data/huggingface_home}
