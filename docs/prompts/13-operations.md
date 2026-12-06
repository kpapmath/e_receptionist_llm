# 13 · Operations and release

```text
SETUP AND LAUNCH
- scripts/setup_ubuntu.sh and setup_macos.sh: venv, requirements, llama.cpp, whisper.cpp, ffmpeg,
  optional voices; docs/setup-ubuntu.md and setup-macos.md explain each step and what needs internet.
- scripts/run_llama_server.sh (loopback, Jinja templates, NGL for GPU offload), scripts/valhalla.sh
  (build, elevation, serve, stop), main.py, desktop.py, scripts/install_desktop_launcher.sh.
- scripts/check_components.py and GET /health for status.

MONITORING (platania_guide/monitor.py)
- Step logs with timings to a ring buffer (admin panel) and a rotating file data/logs/guide.log.
  Guest messages only when monitoring.include_messages is true.

DATA REFRESH
- Edit YAML → compute_routes.py (when places moved or the graph changed) → build_catalog.py →
  restart. Rollback with build_catalog.py --rollback.

DOCUMENTATION (docs/)
- README.md (overview, start locally, docs index, layout), quickstart.md, architecture.md,
  data-refresh.md, establishment-data.md, release-checklist.md, setup guides, the visitor policy and
  model prompt, the implementation roadmap, and these prompts. Update them with every feature.

RELEASE CHECKS (docs/release-checklist.md)
- Full test suite; extractor evaluation with the installed model; real routes in every mode; an
  offline cold start with the internet disconnected (browser and kiosk); kiosk idle reset and
  recovery; photo credits and source links; loopback binding; logging settings; temporary audio
  removal; licences of model weights, OSM data, SRTM, photos, ratings and menus.
```
