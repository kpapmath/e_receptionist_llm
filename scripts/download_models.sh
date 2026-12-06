#!/usr/bin/env bash
# Download model weights into models/. Needs internet once; runtime uses local files only.
#   scripts/download_models.sh          # default LLM + whisper model
#   scripts/download_models.sh --alt    # also the smaller Qwen3 1.7B Q8_0 for latency comparison
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
source scripts/versions.env
mkdir -p models/llm models/whisper

fetch() {  # url dest
  if [ -s "$2" ]; then echo "have $2"; return; fi
  echo "downloading $2"
  curl -fL --retry 3 -C - -o "$2.part" "$1"
  mv "$2.part" "$2"
}

fetch "https://huggingface.co/$LLM_REPO/resolve/main/$LLM_FILE" "models/llm/$LLM_FILE"
if [ "${1:-}" = "--alt" ]; then
  fetch "https://huggingface.co/$LLM_ALT_REPO/resolve/main/$LLM_ALT_FILE" "models/llm/$LLM_ALT_FILE"
fi
fetch "https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-$WHISPER_MODEL.bin" \
      "models/whisper/ggml-$WHISPER_MODEL.bin"
ls -lh models/llm models/whisper
