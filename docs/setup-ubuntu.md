# Ubuntu setup

**Supported target:** Ubuntu 26.04 LTS on x86_64 (the development machine: 8 cores, 28 GB RAM, NVIDIA RTX 3060 12 GB). Other LTS releases should work with the same steps.

Pinned versions are in `scripts/versions.env`: llama.cpp `b12500`, whisper.cpp `v1.9.5`, Valhalla image `3.9.3`, Qwen3 4B Q4_K_M, whisper `base`. Python dependencies are pinned in `requirements.txt` and tested on Python 3.14.4.

## 1. Install (needs internet)

```bash
scripts/setup_ubuntu.sh               # CPU build
GPU=cuda scripts/setup_ubuntu.sh      # with the RTX 3060: CUDA builds of llama.cpp and whisper.cpp
scripts/valhalla.sh build             # Greece OSM extract → routing tiles in data/valhalla/
```

The setup script installs `build-essential cmake git curl ffmpeg espeak-ng`, builds `llama-server` and `whisper-cli` under `vendor/`, downloads the models into `models/`, and builds the development catalog. Rough downloads: Qwen3 4B Q4_K_M about 2.5 GB, whisper base about 150 MB, Greece extract about 400 MB plus tiles.

## 2. Start

```bash
NGL=99 scripts/run_llama_server.sh    # or without NGL for CPU-only; serves 127.0.0.1:8080
scripts/valhalla.sh serve             # 127.0.0.1:8002
.venv/bin/python main.py              # http://127.0.0.1:8000
```

## 3. Verify each component

```bash
.venv/bin/python scripts/check_components.py --json docs/bench-ubuntu-$(date +%F).json
.venv/bin/python scripts/eval_extractor.py
```

`check_components.py` tests Greek and English extraction, driving and walking routes from the configured origin, eSpeak NG synthesis in each released language, and a synthesize-then-transcribe round trip. It records latency and the peak RAM of `llama-server`. Record real-clip results as well: short WAV recordings of local place names (Πλατανιάς, Μηλίνα, Αργαλαστή, Τρίκερι) read by a local speaker.

Compare the smaller model if CPU latency is too high:

```bash
scripts/download_models.sh --alt
MODEL=models/llm/Qwen3-1.7B-Q8_0.gguf scripts/run_llama_server.sh
.venv/bin/python scripts/eval_extractor.py
```

Keep it only if it scores the same as the 4B model on the Greek and English golden cases.

## 4. Offline check

Disconnect the network, then restart all three services and run through `docs/release-checklist.md`.

## Troubleshooting

| Symptom | Check |
| --- | --- |
| `/health` shows `llm.available: false` | `curl 127.0.0.1:8080/health`. The model path is set in `scripts/run_llama_server.sh`. The guide keeps working with the keyword extractor |
| Model returns invalid JSON | Make sure `--jinja` is set and llama.cpp is at least the pinned tag. The app logs `model extraction failed` and falls back |
| `routing.available: false` | `docker ps`, `docker logs platania-valhalla`, `curl 127.0.0.1:8002/status` |
| No route found | The destination point may not snap to a road. Add `access_lat/access_lon` (entrance or parking) to the place |
| Greek voice missing | `espeak-ng --voices=el`. Voice names are under `speech.tts.voices.espeak` |
| Transcription fails | `vendor/whisper.cpp/build/bin/whisper-cli -m models/whisper/ggml-base.bin -f sample.wav -l el` |
| Microphone blocked | Browsers allow microphone access on `http://127.0.0.1` and `localhost`, but not on other plain-HTTP hosts |
