#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"

export OMP_NUM_THREADS=2
export OPENBLAS_NUM_THREADS=2
export ONNX_NUM_THREADS=2
export MKL_NUM_THREADS=2

PY="$(cat .python)"
"$PY" app.py
EXIT_CODE=$?

# Libera o modelo da memória ao fechar o app (opcional)
ollama stop qwen3.5:4b >/dev/null 2>&1 || true
exit "$EXIT_CODE"
