# Quickstart

There are two ways to run the guide. Level 1 starts in about two minutes. Level 2 adds the local language model, voice and real directions.

| | Level 1: basic | Level 2: full |
| --- | --- | --- |
| Understands questions | Keyword rules | Qwen3 4B model (llama-server) |
| Directions | Destination location only, no route steps | Turn-by-turn routes (Valhalla) |
| Voice input / spoken replies | No / Yes, if `espeak-ng` or `say` is installed | Yes / Yes |
| Needs | Python 3.12 | Python 3.12, build tools, Docker, about 10 GB of disk |

Run every command from the project root.

---

## Level 1: basic (no model, no router)

```bash
python3 -m venv .venv                     # skip if .venv already exists
.venv/bin/pip install -r requirements.txt
.venv/bin/python scripts/build_catalog.py data/seed/places.yaml --allow-unverified
.venv/bin/python main.py
```

Open **http://127.0.0.1:8000** and try one of these:

- `Can you recommend a beach near here?`
- `Πώς πάω στη Μηλίνα με τα πόδια;`
- `How much for a meal at a taverna for 2 people?`

To stop the guide, press `Ctrl+C`.

> The seed catalog contains **unverified** sample places with approximate coordinates and no prices or opening hours. It is for trying the app only. It is not ready for guests.

---

## Level 2: full setup

### 1. Install everything (once, needs internet)

**Ubuntu**

```bash
scripts/setup_ubuntu.sh             # CPU only
GPU=cuda scripts/setup_ubuntu.sh    # NVIDIA GPU (needs the CUDA toolkit)
```

**macOS (Intel)**

```bash
scripts/setup_macos.sh              # needs Xcode command line tools and Homebrew
```

The script installs system packages, creates `.venv` and builds `llama-server` and `whisper-cli` under `vendor/`. It also downloads the model files into `models/` and builds the catalog. You can safely run it again; finished steps are skipped.

### 2. Build the routing map (once, needs internet and Docker, 30+ minutes)

```bash
scripts/valhalla.sh build
```

### 3. Start the services (three terminals, works offline)

```bash
# Terminal 1: language model on 127.0.0.1:8080
scripts/run_llama_server.sh             # CPU
NGL=99 scripts/run_llama_server.sh      # GPU build: load the whole model on the GPU

# Terminal 2: router on 127.0.0.1:8002 (runs in the background)
scripts/valhalla.sh serve

# Terminal 3: the guide on 127.0.0.1:8000
.venv/bin/python main.py
```

### 4. Check that everything is connected

```bash
.venv/bin/python scripts/check_components.py
curl -s http://127.0.0.1:8000/health
```

Each component shows as available or missing. If a component is missing, the guide keeps working without it:

- No language model: the keyword rules handle questions instead.
- No router: the guide shows the destination's location instead of a route.
- No speech: the microphone and Listen buttons stop working.

### 5. Stop

Press `Ctrl+C` in terminals 1 and 3. To stop the router, run `scripts/valhalla.sh stop`.

---

## Desktop app (no browser)

The guide also runs as a standalone app in its own window:

```bash
.venv/bin/pip install -r requirements-desktop.txt   # once (pywebview + Qt, about 150 MB)
.venv/bin/python desktop.py                         # normal window
.venv/bin/python desktop.py --fullscreen            # kiosk / guest screen
scripts/install_desktop_launcher.sh                 # Ubuntu: add it to the applications menu
```

The app runs the guide itself; start `llama-server` and Valhalla as usual for the full experience.

---

## Using the guide

- **Language:** *Auto* detects Greek or English from each message, or you can pick one.
- **Starting point:** directions start from Camping Louisa unless you pick a village, beach or sight.
- **Voice:** press the microphone, speak, then press it again to stop. You can fix the transcript before sending it.
- **Replies** are text only and kept to about one minute of reading (`reply.max_words` in `config/settings.yaml`). Each place has a 📍 button that opens Google Maps directions from your starting point. Long route step lists are cut, and the full route is in Google Maps.
- **Listen** (reads the reply aloud) is off by default. To turn it on, set `speech.tts.backend: auto`.
- **Follow-ups:** after a place comes up, short replies such as `by car` or `for 4 people` refer to that place.

The guide only answers about places within 60 km of Platania. It politely declines anything else.

---

## Common tasks

| Task | Command |
| --- | --- |
| Run the tests | `.venv/bin/python -m pytest` |
| Rebuild the catalog after editing the YAML | `.venv/bin/python scripts/build_catalog.py data/seed/places.yaml --allow-unverified` |
| Undo the last catalog build | `.venv/bin/python scripts/build_catalog.py --rollback` |
| Test the model on the golden questions | `.venv/bin/python scripts/eval_extractor.py` (add `--rules` for the keyword rules) |
| Try the smaller, faster model | `scripts/download_models.sh --alt`, then `MODEL=models/llm/Qwen3-1.7B-Q8_0.gguf scripts/run_llama_server.sh` |
| Use a different port | `.venv/bin/python main.py --port 8001` |

---

## Troubleshooting

**`llama-server` build fails with missing `bundle[hash].js` / `bundle[hash].css`.**
The build tried to download llama.cpp's web UI, which the guide doesn't use. The setup scripts now skip it. Clear the failed download and build again:

```bash
rm -rf vendor/llama.cpp/build
GPU=cuda scripts/setup_ubuntu.sh
```

**CUDA build fails with `unsupported GNU version`.**
Your CUDA toolkit is older than your system's C++ compiler. CUDA 12.4 supports up to GCC 13. Install a supported compiler and point the build at it:

```bash
sudo apt install g++-13
rm -rf vendor/llama.cpp/build
cmake -S vendor/llama.cpp -B vendor/llama.cpp/build -DLLAMA_CURL=OFF -DLLAMA_USE_PREBUILT_UI=OFF \
      -DGGML_CUDA=ON -DCMAKE_CUDA_HOST_COMPILER=g++-13
cmake --build vendor/llama.cpp/build --config Release -j "$(nproc)" --target llama-server
```

Or build for CPU only by running `scripts/setup_ubuntu.sh` without `GPU=cuda`.

**`Refusing to bind to a non-loopback address`.**
This is intentional. The first release only listens on `127.0.0.1`, so only the same computer can reach it.

**Replies say the route can't be checked.**
Valhalla isn't running or has no map. Run `scripts/valhalla.sh build` once, then `scripts/valhalla.sh serve`.

**The Greek voice is missing on macOS.**
Install *Melina* in System Settings › Accessibility › Spoken Content › System voice › Manage voices.

---

## Before real guests use it

1. Confirm the campsite entrance and the centre point, then set `verified: true` in `config/settings.yaml`.
2. Replace the seed with reviewed places; see [data-refresh.md](data-refresh.md).
3. Go through [release-checklist.md](release-checklist.md).
