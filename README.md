# Camping Louisa local guide

An offline sightseeing guide for guests at Camping Louisa in Platania, South Pelion. Guests ask in Greek or English, by typing or speaking, about beaches, villages, sights, restaurants, cafés and bars within 60 km of Platania. The guide answers with recommendations, walking or driving directions, and approximate costs per person.

Everything runs on `127.0.0.1`. Python decides what may be shown. The local language model only turns the question into structured fields. Python then checks scope, enforces the radius, resolves places in the SQLite catalog, routes with Valhalla, calculates costs, and writes every reply from localized templates.

- Plan: [documents/platania_local_ai_implementation_plan.md](documents/platania_local_ai_implementation_plan.md)
- Visitor policy: [documents/platania_local_ai_guide_prompt.md](documents/platania_local_ai_guide_prompt.md)
- Architecture: [docs/architecture.md](docs/architecture.md)
- Setup: [Ubuntu](docs/setup-ubuntu.md) · [macOS](docs/setup-macos.md)
- Catalog research and refresh: [docs/data-refresh.md](docs/data-refresh.md)
- Release checks: [docs/release-checklist.md](docs/release-checklist.md)

## Quick start (no model or router needed)

```bash
.venv/bin/pip install -r requirements.txt
.venv/bin/python scripts/build_catalog.py data/seed/places.yaml --allow-unverified
.venv/bin/python main.py            # http://127.0.0.1:8000
.venv/bin/python -m pytest
```

Without `llama-server` the guide uses its keyword extractor. Without Valhalla it shows the destination's location and says it can't verify a route; it never makes up route steps. `GET /health` reports which components are available.

## Status

| Area | State |
| --- | --- |
| App, catalog schema, importer with rollback, radius checks, costs, scope rules, templates (el, en), browser UI with voice controls | Implemented and tested (`pytest`: 100 tests) |
| llama.cpp, whisper.cpp, eSpeak NG / `say`, Valhalla | Adapters and setup scripts written. Install with `scripts/setup_ubuntu.sh` or `scripts/setup_macos.sh`, then run `scripts/check_components.py` |
| Place catalog | `data/seed/places.yaml` is an **unverified** development seed with approximate coordinates and no prices or hours. The 25–40 reviewed places come from the research workflow |
| Campsite entrance and centre point | Placeholders in `config/settings.yaml` (`verified: false`). Confirm both and update the file |
| French, German, Italian | Not released. See `platania_guide/i18n.py` for how to add them |

## Layout

```
config/settings.yaml      campsite identity, centre, radius, languages, backends
platania_guide/           application package
  app.py                  FastAPI: /, /health, /api/config, /chat, /transcribe, /speak
  guide.py                pipeline: extract → validate → resolve → handler → template
  llm.py, prompts.py      llama-server extractor (JSON schema) + keyword fallback
  catalog/                SQLite schema, migrations, repository, importer
  geo.py, text.py         WGS84 geodesic distance; accent and transliteration search keys
  routing.py              Router interface + Valhalla adapter
  costs.py, freshness.py  per-person estimates; hours, staleness and price validity
  speech/                 whisper.cpp STT; say / eSpeak NG TTS
  i18n.py                 every visitor-facing sentence
  web/                    browser UI
data/seed/                catalog YAML sources
scripts/                  setup, model download, Valhalla, catalog build, checks, evaluation
tests/                    pytest suite and golden multilingual questions
```
