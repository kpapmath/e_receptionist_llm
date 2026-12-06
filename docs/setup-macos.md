# macOS setup (Intel)

The recorded Intel development Mac used macOS 13.7.8 Ventura, a four-core Core i5, and 64 GB RAM. The supplied installer builds llama.cpp and whisper.cpp for CPU. Use Python 3.12 or later and run from the project root. [Pinned runtime versions](../scripts/versions.env)

## Install

```bash
xcode-select --install            # if the command line tools are absent
scripts/setup_macos.sh             # requires Homebrew
```

The script uses Homebrew for CMake and ffmpeg, creates or reuses `.venv`, builds the local binaries, downloads model weights, and builds the development catalog if a snapshot is absent. If the app reports a schema mismatch, rebuild from the intended YAML using the current importer. [Catalog workflow](data-refresh.md)

## Start routing and the app

Start a Docker daemon that can run the pinned amd64 image. Build the tiles while online the first time, then serve them locally.

```bash
scripts/valhalla.sh build
scripts/valhalla.sh serve
scripts/run_llama_server.sh        # model terminal, 127.0.0.1:8080
.venv/bin/python main.py            # app terminal, 127.0.0.1:8000
```

A native Valhalla installation can serve the same interface on port 8002. Build its graph from a Greece OSM extract and point `routing.base_url` at that local service. [Valhalla native build documentation](https://valhalla.github.io/valhalla/building/)

The desktop app runs the same local server in a Qt window. [Desktop and kiosk instructions](quickstart.md#run-the-desktop-kiosk)

## Verify model and speech

```bash
curl -s http://127.0.0.1:8000/health
.venv/bin/python scripts/eval_extractor.py
```

The microphone uses ffmpeg and the local Whisper model. Playback uses macOS `say` when enabled with `speech.tts.backend: auto`. List installed voices with `say -v '?'` and test the configured voices. Install missing voices through macOS system voice settings before an offline check.

```bash
say -v Melina "Καλώς ήρθατε στην Πλατανιά"
say -v Samantha "Welcome to Platania"
```

The shipped settings name specific macOS voices for Greek, English, German, French, and Italian. To enable playback in another language, add an installed voice under that language code in `speech.tts.voices.say`. Use the [component diagnostics](quickstart.md#check-the-components) for the Greek and English test configuration. Record warm and cold latency on the Intel Mac before comparing model sizes, then complete the [offline release checks](release-checklist.md#offline-run).
