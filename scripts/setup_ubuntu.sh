#!/usr/bin/env bash
# Install local runtimes for the Camping Louisa guide on Ubuntu (x86_64).
# Needs internet access. After it finishes, everything runs offline.
#
#   scripts/setup_ubuntu.sh            # CPU build
#   GPU=cuda scripts/setup_ubuntu.sh   # NVIDIA CUDA build (needs the CUDA toolkit)
#
# Steps can be re-run; existing builds and downloads are skipped.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
source scripts/versions.env
GPU="${GPU:-cpu}"
JOBS="$(nproc)"

echo "== Machine =="
lsb_release -ds 2>/dev/null || true
echo "arch: $(uname -m)  cores: $JOBS  RAM: $(free -g | awk '/Mem:/{print $2}') GB  free disk: $(df -h . | awk 'NR==2{print $4}')"
command -v nvidia-smi >/dev/null && nvidia-smi --query-gpu=name,memory.total --format=csv,noheader || echo "no NVIDIA GPU detected"

echo "== System packages (sudo) =="
sudo apt-get update
sudo apt-get install -y build-essential cmake git curl ffmpeg espeak-ng python3-venv
[ "$GPU" = "cuda" ] && ! command -v nvcc >/dev/null && sudo apt-get install -y nvidia-cuda-toolkit

echo "== Python environment =="
[ -d .venv ] || python3 -m venv .venv
.venv/bin/pip install -r requirements.txt

mkdir -p vendor models/llm models/whisper

echo "== llama.cpp $LLAMA_CPP_TAG =="
[ -d vendor/llama.cpp ] || git clone --depth 1 --branch "$LLAMA_CPP_TAG" https://github.com/ggml-org/llama.cpp vendor/llama.cpp
if [ ! -x vendor/llama.cpp/build/bin/llama-server ]; then
  # The guide starts llama-server with --no-webui, so skip downloading the embedded chat UI.
  flags=(-DLLAMA_CURL=OFF -DLLAMA_USE_PREBUILT_UI=OFF)
  [ "$GPU" = "cuda" ] && flags+=(-DGGML_CUDA=ON)
  cmake -S vendor/llama.cpp -B vendor/llama.cpp/build "${flags[@]}"
  cmake --build vendor/llama.cpp/build --config Release -j "$JOBS" --target llama-server llama-cli
fi

echo "== whisper.cpp $WHISPER_CPP_TAG =="
[ -d vendor/whisper.cpp ] || git clone --depth 1 --branch "$WHISPER_CPP_TAG" https://github.com/ggml-org/whisper.cpp vendor/whisper.cpp
if [ ! -x vendor/whisper.cpp/build/bin/whisper-cli ]; then
  flags=()
  [ "$GPU" = "cuda" ] && flags+=(-DGGML_CUDA=ON)
  cmake -S vendor/whisper.cpp -B vendor/whisper.cpp/build "${flags[@]}"
  cmake --build vendor/whisper.cpp/build --config Release -j "$JOBS" --target whisper-cli
fi

echo "== Model weights =="
scripts/download_models.sh

echo "== Speech output voices =="
espeak-ng --voices=el | sed -n '1,3p'
espeak-ng --voices=en | grep -i 'en-gb' | head -2

echo "== Catalog =="
[ -f data/catalog.sqlite ] || .venv/bin/python scripts/build_catalog.py data/seed/places.yaml --allow-unverified

cat <<EOF

Done. Next:
  scripts/valhalla.sh build        # routing graph (Docker, downloads the Greece extract)
  scripts/run_llama_server.sh      # language model on 127.0.0.1:8080
  scripts/valhalla.sh serve        # router on 127.0.0.1:8002
  .venv/bin/python main.py         # guide on http://127.0.0.1:8000
  .venv/bin/python scripts/check_components.py
EOF
