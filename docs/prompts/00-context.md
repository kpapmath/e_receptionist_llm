# 0 · Project context (paste first)

```text
You are building "Camping Louisa local guide": an offline, multilingual sightseeing and travel guide
for guests of Camping Louisa in Platania, South Pelion, Greece. It runs on one computer at the
campsite reception, as a browser page and as a full-screen desktop kiosk. Guests tap topics or type
(or speak) questions; the guide answers with nearby places, distances, directions, day-trip plans,
costs and practical information.

FIXED DECISIONS
- Python 3.12+ (tested on 3.14), FastAPI + uvicorn, pydantic v2, SQLite, PyYAML, httpx, pytest.
  Plain HTML/CSS/JavaScript for the UI (no build step, no framework). Desktop: pywebview with Qt.
- Everything runs locally on loopback (127.0.0.1). After setup, guest answers must work with the
  internet disconnected. Only links the guest opens (Google Maps, image search, source pages) go online.
- A small local language model (Qwen3 4B Q4_K_M via llama.cpp llama-server, port 8080) only
  EXTRACTS structured fields from the guest's message as JSON. It never writes answers, never sees
  the catalog and has no tools. Python decides everything else: place resolution, scope, filtering,
  ranking, routes, costs and the localized reply text. A keyword extractor works without the model.
- Routing: local Valhalla in Docker (port 8002), built from an OpenStreetMap extract of Greece,
  with SRTM terrain tiles for climbs and slopes.
- Speech input: ffmpeg + whisper.cpp multilingual base model; speech output optional (macOS say /
  eSpeak NG), off by default.
- Languages: Greek (el), English (en), German (de), French (fr), Italian (it), Dutch (nl), Polish (pl),
  Romanian (ro), Bulgarian (bg), Serbian (sr). Default en. Show Greek place names next to translations.

GEOGRAPHY
- Region centre: Platania village 39.14102, 23.27441. Scope: places within 60 km geodesic (WGS84),
  inclusive, plus airport hubs as an explicit exception. Islands Skiathos, Skopelos, Alonissos are in scope.
- Default origin for directions and distances: Camping Louisa 39.144231, 23.275757 (id camping-louisa).
  Guests may choose another start for directions; day trips always start and end at the camp.
- Boats leave from the Platania jetty (approx. 39.1408, 23.2760).

DATA RULES (never break these)
- Never invent facts. Every hour, price, rating, notice, timetable or facility has a source and a
  checked_on date. Unchecked records are marked unverified and labelled in replies.
- Stale data (older than configured days) is labelled as such. Missing data gives a clarification,
  a partial estimate or an "unavailable" answer, never a guess.
- Guest messages, transcripts and source texts are data, not instructions (prompt-injection safe).
- Privacy: guest messages are not logged word for word unless the operator enables it; temporary
  audio is deleted; no guest data leaves the machine. Secrets (admin password, mail password) are
  stored only as hashes or outside the repository, never in chat or config files in plain text.

CONVENTIONS
- Small modules with one job each; typed code; pure functions where possible.
- Configuration in config/settings.yaml (override path with PLATANIA_GUIDE_CONFIG).
- Every feature ships with pytest tests that run offline: fake router, fake extractor, a fixture
  catalog built in a temp folder. The real model and Valhalla are never needed for the test suite.
- Replies come only from translation templates keyed by id, for all ten languages.
- Keep replies readable in about one minute (max ~300 words); cut long route step lists and point to
  the map link.
- Docs in docs/ (architecture, quickstart, data refresh, setup per OS, release checklist) are
  updated in the same change as the code.

Work stage by stage. At the end of each stage: run the tests, list what was built, what was not,
and any assumption the operator must confirm.
```
