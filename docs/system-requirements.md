# Camping Louisa Guide System Requirements

The basic guide runs on one computer with a local catalog and a browser or desktop window. Guests can browse listings and ask text questions offline. Local AI, voice, and live routing each have additional requirements.

## Desktop installer targets

| Operating system | Installer target |
| --- | --- |
| Ubuntu | 24.04 or later on x86-64, using the .deb built on Ubuntu 24.04. A package built on a newer Ubuntu release may require that release. |
| macOS | macOS 12 or later on Apple silicon, using the arm64 .dmg. The repository also documents running from source on an Intel Mac. |
| Windows | Windows 10 or 11 on x64, using the setup .exe. |

The installer bundles Python, Qt WebEngine, a SQLite catalog snapshot, and photos. The desktop app needs a graphical session, permission to write to its per-user data folder, and permission to open a local loopback port.

## Minimum hardware requirements

These are planning estimates for a single guide computer. RAM figures include the operating system and one browser or desktop kiosk window. CPU and RAM thresholds have yet to be benchmarked.

| Component | Basic text guide | Guide with local AI and microphone |
| --- | --- | --- |
| CPU | 2 cores on a supported 64-bit platform | 4 cores on a supported 64-bit platform |
| RAM | 4 GB | 8 GB |
| Free disk space | 2 GB | 5 GB |

A dedicated GPU is optional. The bundled x86-64 AI and speech runtimes use AVX2, FMA, and F16C. The Apple silicon AI runtime supports Metal.

The Ubuntu package in this checkout reports about 604 MiB installed. The Qwen3 and Whisper model files add about 2.5 GiB. Free-space figures allow for installation and working files. The operating system must already be installed.

For live routing, budget additional disk space and RAM for Docker, Valhalla, and the routing and elevation tiles. Actual usage depends on the map area and configuration. Test response times on the intended machine with the features guests will use.

## Running from source

Use Python 3.12 or later, a virtual environment with `requirements.txt` installed, and a compatible SQLite catalog at data/catalog.sqlite. The pinned dependencies were tested on Python 3.14.4 on Ubuntu 26.04.

Run `python main.py` and open http://127.0.0.1:8000 in a browser on the same machine. For the desktop window or kiosk, also install `requirements-desktop.txt` for PyQt6 and Qt WebEngine, then run `python desktop.py` or add --fullscreen. The desktop launcher picks a free local port by default.

## Requirements for optional features

### Local AI

Use llama.cpp and the Qwen3 4B GGUF model. The packaged app starts the bundled runtime when the model is available. When running from source, start `llama-server` on 127.0.0.1:8080. The guide falls back to keyword extraction if the model is unavailable.

### Microphone input

Use a microphone with recording permission, `whisper-cli`, and the Whisper base model. Install `ffmpeg` if audio needs conversion to 16 kHz mono WAV.

### Spoken replies

Set `speech.tts.backend` to auto and install the relevant system voice. The guide uses macOS say or eSpeak NG on other systems. The shipped setting is none.

### Live routing and timed outings

Run Valhalla on 127.0.0.1:8002 with built routing tiles. The supplied setup uses Docker and downloads routing data during preparation. Terrain-dependent results also use elevation data. When available, routes from camp can come from the catalog. Without live routing or a saved route, the guide can show labelled straight-line distances.

## Internet and offline setup

The installed desktop app can fetch the model weights on first start. For an offline installation, copy `models/llm/Qwen3-4B-Q4_K_M.gguf` and `models/whisper/ggml-base.bin` into the matching paths under the app’s user data folder. Set `PLATANIA_GUIDE_NO_DOWNLOAD=1` to disable automatic downloads. Prepare any routing image and tiles while online. External Google Maps and additional photo searches need internet access.

## Startup checks

For a source installation, run `python desktop.py --check` inside the virtual environment to confirm the local server responds. In browser mode, open http://127.0.0.1:8000/health to check the catalog and configured services. For guest use, install the reviewed catalog and verify the features you intend to offer on the target machine.

## Project references

- [Installer guide](installers.md)
- [Quickstart](quickstart.md)
- [Application metadata](../pyproject.toml) and [pinned dependencies](../requirements.txt)
- [Default settings](../config/settings.yaml) and [Ubuntu package metadata](../packaging/linux/control)
