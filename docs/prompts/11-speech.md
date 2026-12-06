# 11 · Speech

```text
SPEECH INPUT (platania_guide/speech/stt.py)
- POST /transcribe accepts recorded audio up to server.max_audio_bytes. Convert with ffmpeg to
  16 kHz mono WAV in a temporary folder, run whisper.cpp (whisper-cli, multilingual ggml-base.bin)
  with the selected language or auto-detect, return the text, delete the temporary files.
- The transcript is shown for editing; it is only sent when the guest confirms (via_voice=true).
- /health reports whether the binary and model exist.

SPEECH OUTPUT (platania_guide/speech/tts.py), optional, off by default (tts.backend none)
- auto: macOS `say` with configured voices, eSpeak NG elsewhere. POST /speak reads a reply from a
  short-lived reply cache by response id (never arbitrary text), returns audio.

SETUP
- scripts/setup_ubuntu.sh / setup_macos.sh build whisper.cpp in vendor/ and llama.cpp
  (-DLLAMA_USE_PREBUILT_UI=OFF), scripts/download_models.sh fetches Qwen3-4B-Q4_K_M.gguf (and
  --alt Qwen3-1.7B-Q8_0) and the whisper model with checksums.
- scripts/check_components.py measures latency and runs a synthesis → transcription round trip.

ACCEPTANCE
- Tests with fake binaries: size limit, temp-file cleanup, missing binary → clear unavailable status.
```
