# Quickstart

Run the commands from the project root with Python 3.12 or later. Start with the basic guide, then add Qwen3, Valhalla, and speech services as needed.

## Run the basic guide

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python scripts/build_catalog.py data/seed/places.yaml --allow-unverified
.venv/bin/python main.py
```

Open [the local guide](http://127.0.0.1:8000). Try **Beaches**, ask “Can you recommend a taverna?”, or use **Expand description** on a result. The basic guide uses keyword extraction when the model is unavailable. A missing router leaves place details and labelled straight-line distances available, while routed directions and timed day trips require Valhalla.

The YAML seed and its SQLite build are for development. Use the reviewed-catalog workflow before serving guests. [Catalog research and refresh](data-refresh.md)

## Add model, routes, and voice

1. Install the local runtimes and download their data using the [Ubuntu guide](setup-ubuntu.md) or [macOS guide](setup-macos.md). Install and start Docker if you use the bundled Valhalla workflow.
2. Run `scripts/valhalla.sh build` once while online to build routing tiles, and `scripts/valhalla.sh elevation` for the terrain data used for cycling climbs and boat routes. Retain the local image and tiles for offline starts. Then run `.venv/bin/python scripts/compute_routes.py` and rebuild the catalog to store journeys from the camp.
3. Start the model and router, then the guide. If the guide was started earlier, restart it after updating its catalog or settings.

```bash
scripts/run_llama_server.sh             # terminal 1, Qwen3 on 127.0.0.1:8080
scripts/valhalla.sh serve              # starts a detached container on 127.0.0.1:8002
.venv/bin/python main.py               # terminal 2, app on 127.0.0.1:8000
```

Use `NGL=99 scripts/run_llama_server.sh` with the CUDA build if GPU offload fits the machine. Press `Ctrl+C` in the model and app terminals to stop them. Run `scripts/valhalla.sh stop` to stop the router.

### Check the components

- Open [the health endpoint](http://127.0.0.1:8000/health) to see the catalog and local dependency status. `tts.available: false` is expected with the shipped `speech.tts.backend: none`.
- Run `.venv/bin/python scripts/eval_extractor.py` with the model running, or add `--rules` to exercise the built-in keyword extractor.
- Use `scripts/check_components.py` for component latency and the synthesis-to-transcription check. The current script has spoken fixtures for Greek and English. Use a copy of the configuration limited to `languages.released: [el, en]` with `speech.tts.backend: auto` and the required voices installed. Point `PLATANIA_GUIDE_CONFIG` at that copy when running the script. Check additional languages manually on each target platform.
- For an offline smoke test, disconnect internet access, restart the configured services, and follow the [release checklist](release-checklist.md).

## Run the desktop kiosk

```bash
.venv/bin/pip install -r requirements-desktop.txt
.venv/bin/python desktop.py
.venv/bin/python desktop.py --fullscreen
```

Run one desktop command at a time. The desktop launcher starts its own app server on a free loopback port by default. Keep the model and Valhalla running independently. On Ubuntu, `scripts/install_desktop_launcher.sh` adds the app to the applications menu (use `KIOSK=1` for a full-screen launcher). The launcher's `StartupWMClass` matches the app ID, so the taskbar shows the guide's icon. Run `.venv/bin/python desktop.py --check` to test desktop server startup without opening the Qt window.

## Use the guide

- **Home screen.** Pick a topic or type a question. The welcome avatar has a still image for reduced-motion preferences. Click or tap the text box to open the full-width on-screen keyboard. Use **Previous** to return through questions and answers up to the topic page.
- **Language.** Choose Greek, English, German, French, Italian, Dutch, Polish, Romanian, Bulgarian, or Serbian, or use Auto. In Auto, interpretation depends on the extractor in use.
- **Voice.** Click the microphone to start and click again to stop. Review or edit the transcript before sending. To enable **Listen**, set `speech.tts.backend: auto` and install the relevant system voice. Replies appear in text.
- **Directions.** Camping Louisa is the default origin. For regular directions you can choose a different start. The search area stays centred on Platania. Google Maps and additional photo searches need internet access when opened.
- **Plan your day.** Choose interests, day, 2–10 hours, and one to four stops. The itinerary starts and finishes at Camping Louisa. Driving plans offer limits of up to 5, 10, 15, 20, 30, 40, 50, or 60 km from camp to a stop, bands of 5–15, 15–30, or 30–60 km, or any distance within the guide area. Walking skips that question. Set a separate first-leg maximum of 1, 2, 5, 10, 15, 20, 30, or 45 km, or use the trip limit. The answer lists each route leg and return, and **Try another plan** varies suitable stops. Check boat connections separately for island ideas.
- **Follow-ups.** Use the buttons to adjust choices, expand the search or a place description, or page through results. Distance buttons offer "up to" limits (1–30 km) and from–to bands (1–5, 5–15, 15–30 km, over 30 km). For beaches, "What kind of beach do you prefer?" offers organised (sunbeds, umbrellas or a beach bar), natural with a taverna nearby, or quiet and natural with no facilities; each beach is exactly one of these. **Getting there?** offers car, motorbike, bicycle, on foot and boat. Bicycle answers show the total climb and the steepest stretch; on foot uses walking paths with round-trip choices capped at 30 km and advice on water, clothing and footwear; boat lists beaches reachable by sea taxi from the Platania jetty. Short replies such as “by car” or “for 4 people” can refer to a recently resolved place. Use **New start** to clear the session.

## Common tasks

| Task | Command |
| --- | --- |
| Run the tests | `.venv/bin/python -m pytest` |
| Rebuild the development catalog after editing the YAML | `.venv/bin/python scripts/build_catalog.py data/seed/places.yaml --allow-unverified` |
| Restore the previous catalog snapshot | `.venv/bin/python scripts/build_catalog.py --rollback` |
| Try the smaller model | `scripts/download_models.sh --alt`, then `MODEL=models/llm/Qwen3-1.7B-Q8_0.gguf scripts/run_llama_server.sh` |
| Change the browser server port | `.venv/bin/python main.py --port 8001` |
| Configure the operator panel | `.venv/bin/python scripts/set_admin_password.py` |

Restart the browser or desktop server after rebuilding or rolling back the catalog. A rollback to a different SQLite schema also needs the compatible app revision.

## Troubleshooting

| Symptom | Check |
| --- | --- |
| Catalog schema mismatch | Rebuild from the intended YAML using the current app before restarting. |
| Model unavailable or invalid JSON | Check `http://127.0.0.1:8080/health` and start it with [the supplied launcher](../scripts/run_llama_server.sh), which enables Jinja. |
| llama.cpp build tries to download the web UI | Reconfigure the build with `-DLLAMA_USE_PREBUILT_UI=OFF` or use the supplied setup script. |
| Routing unavailable | Check that Valhalla is running with a built graph and that `http://127.0.0.1:8002/status` answers. Check destination access coordinates for isolated failures. |
| Microphone unavailable | Use loopback, grant microphone access, and check the ffmpeg binary, whisper.cpp executable, and model path. |
| Missing system voice or CUDA build failure | See [macOS setup](setup-macos.md) or [Ubuntu setup](setup-ubuntu.md). |
