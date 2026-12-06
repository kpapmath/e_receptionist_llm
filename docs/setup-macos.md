# macOS setup (Intel)

**Recorded development Mac:** macOS 13.7.8 Ventura, 4-core Intel Core i5, 64 GB RAM. The setup uses CPU builds of llama.cpp and whisper.cpp. Check Ollama's macOS requirements before considering it on Ventura.

## 1. Install (needs internet)

```bash
xcode-select --install            # if not already installed
scripts/setup_macos.sh            # cmake + ffmpeg via Homebrew, builds, model downloads, catalog
```

The script reuses the existing `.venv`. It also checks that the speech voices are installed: Melina (Greek), Samantha (English), plus Thomas, Anna and Alice for later French, German and Italian. Install any missing voices under **System Settings → Accessibility → Spoken Content → System voice → Manage Voices**, then test:

```bash
say -v Melina "Καλώς ήρθατε στην Πλατανιά"
say -v Samantha "Welcome to Platania"
```

## 2. Routing

Docker was unreachable during planning. Choose one of these:

- **Docker Desktop:** start it, then run `scripts/valhalla.sh build` and `scripts/valhalla.sh serve`. The image is amd64, which runs natively on Intel.
- **Native build:** follow the [Valhalla build instructions](https://valhalla.github.io/valhalla/building/). Then build tiles from `greece-latest.osm.pbf` with `valhalla_build_config` and `valhalla_build_tiles`, and run `valhalla_service valhalla.json 1` on port 8002.

## 3. Start and verify

```bash
scripts/run_llama_server.sh       # CPU, 127.0.0.1:8080
.venv/bin/python main.py
.venv/bin/python scripts/check_components.py --json docs/bench-macos-$(date +%F).json
.venv/bin/python scripts/eval_extractor.py
```

The 4-core i5 is much slower than the Ubuntu GPU machine, so record cold and warm latency. If extraction takes more than a few seconds, compare Qwen3 1.7B Q8_0 (see the Ubuntu guide).

## Troubleshooting

See the table in `docs/setup-ubuntu.md`. On macOS, `say` writes WAV via `--file-format=WAVE`. If `/speak` returns 503, run `say -v Melina -o /tmp/t.wav --file-format=WAVE --data-format=LEI16@22050 test`.
