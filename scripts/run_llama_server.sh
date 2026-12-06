#!/usr/bin/env bash
# Start llama-server on 127.0.0.1:8080 with the configured Qwen3 model.
#   scripts/run_llama_server.sh                 # CPU
#   NGL=99 scripts/run_llama_server.sh          # offload all layers to the GPU (CUDA build)
#   MODEL=models/llm/Qwen3-1.7B-Q8_0.gguf scripts/run_llama_server.sh
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
source scripts/versions.env

BIN="${LLAMA_SERVER:-vendor/llama.cpp/build/bin/llama-server}"
command -v "$BIN" >/dev/null || BIN="$(command -v llama-server || true)"
[ -n "$BIN" ] || { echo "llama-server not found; run scripts/setup_*.sh" >&2; exit 1; }
MODEL="${MODEL:-models/llm/$LLM_FILE}"
[ -f "$MODEL" ] || { echo "model $MODEL missing; run scripts/download_models.sh" >&2; exit 1; }

# --jinja enables the model chat template (needed for enable_thinking=false and JSON schema output).
exec "$BIN" -m "$MODEL" --host 127.0.0.1 --port "${PORT:-8080}" \
  --ctx-size "${CTX:-4096}" --threads "${THREADS:-$(getconf _NPROCESSORS_ONLN)}" \
  --n-gpu-layers "${NGL:-0}" --jinja --parallel 1 --no-webui
