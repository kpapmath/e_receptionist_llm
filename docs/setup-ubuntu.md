# Ubuntu setup

The recorded Linux development target is Ubuntu x86_64 with an NVIDIA RTX 3060. The setup script supports a CPU build and a CUDA build. The app requires Python 3.12 or later. Exact runtime tags, model file names, and the Valhalla image are pinned in [scripts/versions.env](../scripts/versions.env).

## Install and start

Run from the repository root. Start Docker before using the Valhalla script.

```bash
scripts/setup_ubuntu.sh               # CPU build
# GPU=cuda scripts/setup_ubuntu.sh    # use instead for a CUDA build
scripts/valhalla.sh build             # download Greece OSM data and build the graph
```

The installer creates or reuses `.venv`, installs Python dependencies, builds `llama-server` and `whisper-cli` under `vendor/`, and downloads GGUF and Whisper models into `models/`. It builds the development catalog if the live snapshot is absent. If the running app reports a schema mismatch, rebuild from the intended YAML using the current importer. [Catalog workflow](data-refresh.md)

```bash
scripts/run_llama_server.sh            # model terminal, 127.0.0.1:8080
scripts/valhalla.sh serve              # detached router on 127.0.0.1:8002
.venv/bin/python main.py               # app terminal, 127.0.0.1:8000
```

Set `NGL=99` when launching the CUDA model build if the model fits the GPU. Use the [desktop and kiosk instructions](quickstart.md#run-the-desktop-kiosk) for the application-menu launcher and frameless window.

## Verify

```bash
curl -s http://127.0.0.1:8000/health
.venv/bin/python scripts/eval_extractor.py
```

Follow the [component diagnostics](quickstart.md#check-the-components) before running `check_components.py`, which uses Greek and English spoken fixtures. Speech input uses whisper.cpp and ffmpeg. Speech output is disabled in the shipped configuration. For optional playback, enable `speech.tts.backend: auto` and verify the configured eSpeak NG voices. Complete the [offline release checks](release-checklist.md#offline-run) on the target machine.

## Troubleshooting

| Symptom | Check |
| --- | --- |
| Model unavailable or invalid JSON | Check `127.0.0.1:8080/health`, the installed model path, and the Jinja flag in the supplied launcher. Keyword rules can serve requests when the model fails. |
| CUDA rejects the host compiler | Match the compiler to the installed toolkit, then set `CMAKE_CUDA_HOST_COMPILER` when configuring a new build directory. The CPU build also runs the guide. |
| Router unavailable | Inspect `docker logs platania-valhalla` and check `127.0.0.1:8002/status`. Build the graph before serving it. |
| One destination has no route | Verify `access_lat` and `access_lon` against the real entrance, parking area, or trailhead. |
| Greek voice missing | Check `espeak-ng --voices=el` and `speech.tts.voices.espeak` if optional playback is enabled. |
| Transcription unavailable | Check that the Whisper model and `whisper-cli` exist at the configured paths and that ffmpeg can read the microphone recording. |
