# Camping Louisa local guide

An offline sightseeing and travel guide for guests at Camping Louisa in Platania, South Pelion. Use the browser or desktop kiosk to explore beaches, villages, trails, sights, food, rentals, activities, events, and nearby islands. The guide also covers practical services, airport connections, buses and boats, and approximate visit costs when the catalog has usable prices.

The interface and reply templates support Greek, English, German, French, Italian, Dutch, Polish, Romanian, Bulgarian, and Serbian. Guests can type with the on-screen keyboard or record an editable transcript when local speech input is available. The welcome screen includes a waving e-receptionist and a still image for reduced-motion preferences.

**Plan your day** builds a round trip from Camping Louisa. Choose interests, day, travel mode, time, number of stops, and the distance from camp to the first stop. Driving plans also accept a road-distance limit from camp to each stop. The itinerary shows distances and estimated times for each leg, including the return. **Try another plan** varies eligible stops while keeping the selected limits.

## Start locally

Use Python 3.12 or later and run these commands from the project root.

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python scripts/build_catalog.py data/seed/places.yaml --allow-unverified
.venv/bin/python main.py
```

Open [the local guide](http://127.0.0.1:8000). The seed is for development. It contains unverified records and does not provide reviewed coverage of current hours, prices, or access.

Qwen3 4B runs locally through llama.cpp and extracts structured request fields. Python resolves places, applies geographic and topic rules, reads the SQLite catalog, plans routes and trips with Valhalla, and renders localized replies. Keyword extraction is available without the model. Route steps and timed itineraries require local routing data. Google Maps and image-search links open online when selected.

## Documentation

- [Installers](docs/installers.md) for the Ubuntu `.deb`, macOS `.dmg` and Windows setup, and how to build them.
- [Quickstart](docs/quickstart.md) for running the guide, installing optional services, and using the desktop kiosk.
- [Architecture](docs/architecture.md) for the request path, itinerary rules, storage, and local APIs.
- [Ubuntu setup](docs/setup-ubuntu.md) and [macOS setup](docs/setup-macos.md) for platform-specific installation.
- [Catalog research and refresh](docs/data-refresh.md) for sources, beach establishments, timetables, photos, and publishing.
- [Establishment data and review analytics](docs/establishment-data.md) for venue categories, offline enrichment, and provider permissions.
- [Visitor policy and model prompt](docs/platania_local_ai_guide_prompt.md) for the application and model responsibilities.
- [Release checklist](docs/release-checklist.md) and [implementation roadmap](docs/platania_local_ai_implementation_plan.md) for remaining verification and future work.
- [Email results plan](docs/email-results-plan.md) for the proposed "email me this" feature (not built yet).
- [Prompts to recreate the project](docs/prompts/README.md): staged prompts for rebuilding the guide with an AI coding assistant.

## Project layout

| Path | Purpose |
| --- | --- |
| [config/settings.yaml](config/settings.yaml) | Campsite origin, geographic centre, languages, and backends |
| [platania_guide](platania_guide/) | FastAPI app, request handlers, catalog, local adapters, translated replies, and web UI |
| [desktop.py](desktop.py) | Desktop shell for the same local app |
| [data/seed](data/seed/) | YAML used to build the SQLite snapshot |
| [data/photos](data/photos/) | Catalog photo assets and credit requirements |
| [packaging](packaging/) | Installer builds for Ubuntu, macOS and Windows ([docs/installers.md](docs/installers.md)) |
| [scripts](scripts/) | Setup, model downloads, routing data, catalog publishing, and checks |
| [tests](tests/) | Pytest suite and multilingual extraction fixtures |
