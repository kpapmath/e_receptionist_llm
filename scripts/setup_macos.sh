#!/usr/bin/env bash
# Install local runtimes on macOS (Intel, tested target: macOS 13 Ventura, 4-core i5, 64 GB).
# Needs Xcode command line tools and Homebrew (for cmake/ffmpeg). Internet once; offline afterwards.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
source scripts/versions.env
JOBS="$(sysctl -n hw.ncpu)"

echo "== Machine =="
sw_vers
echo "cpu: $(sysctl -n machdep.cpu.brand_string)  cores: $JOBS  RAM: $(( $(sysctl -n hw.memsize) / 1073741824 )) GB"
df -h . | awk 'NR==2{print "free disk: "$4}'

xcode-select -p >/dev/null || { echo "Install Xcode command line tools: xcode-select --install" >&2; exit 1; }
command -v brew >/dev/null || { echo "Install Homebrew from https://brew.sh" >&2; exit 1; }
brew install cmake ffmpeg

echo "== Python environment (reuses existing .venv) =="
[ -d .venv ] || python3 -m venv .venv
.venv/bin/pip install -r requirements.txt

mkdir -p vendor
[ -d vendor/llama.cpp ] || git clone --depth 1 --branch "$LLAMA_CPP_TAG" https://github.com/ggml-org/llama.cpp vendor/llama.cpp
if [ ! -x vendor/llama.cpp/build/bin/llama-server ]; then
  # Intel Mac: CPU build; Metal is not useful on Intel integrated GPUs.
  cmake -S vendor/llama.cpp -B vendor/llama.cpp/build -DLLAMA_CURL=OFF -DLLAMA_USE_PREBUILT_UI=OFF -DGGML_METAL=OFF
  cmake --build vendor/llama.cpp/build --config Release -j "$JOBS" --target llama-server llama-cli
fi
[ -d vendor/whisper.cpp ] || git clone --depth 1 --branch "$WHISPER_CPP_TAG" https://github.com/ggml-org/whisper.cpp vendor/whisper.cpp
if [ ! -x vendor/whisper.cpp/build/bin/whisper-cli ]; then
  cmake -S vendor/whisper.cpp -B vendor/whisper.cpp/build -DGGML_METAL=OFF
  cmake --build vendor/whisper.cpp/build --config Release -j "$JOBS" --target whisper-cli
fi

scripts/download_models.sh

echo "== Speech voices (System Settings > Accessibility > Spoken Content to install) =="
for v in Melina Samantha Thomas Anna Alice; do
  say -v '?' | grep -q "^$v " && echo "ok  $v" || echo "MISSING $v"
done

[ -f data/catalog.sqlite ] || .venv/bin/python scripts/build_catalog.py data/seed/places.yaml --allow-unverified
echo "Done. Routing: Docker Desktop + scripts/valhalla.sh, or a native build (docs/setup-macos.md)."
