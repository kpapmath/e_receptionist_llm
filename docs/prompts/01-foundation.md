# 1 · Foundation

```text
Create the project skeleton.

LAYOUT
- main.py: starts the FastAPI app on 127.0.0.1:8000 (--port option).
- config/settings.yaml + platania_guide/config.py: pydantic Settings with sections guide (id, name
  el/en, area_label), region (center lat/lon/verified, radius_km 60), origin.default (id, name, lat,
  lon, verified), languages (released list, default, route_locales for Valhalla, sr → en-GB),
  llm (backend llama_server|rules, base_url, model, timeout_s, fallback_to_rules), routing
  (backend valhalla|none, base_url, timeout_s), speech.stt / speech.tts, catalog (path, photos_dir,
  stale_after_days price 365 / hours 180 / place 730), beaches (classification thresholds),
  reply.max_words 300, server (host, port, max_message_chars 800, max_audio_bytes), admin.path,
  kiosk.idle_reset_minutes 5, monitoring (buffer, file, include_messages false).
  resolve_path() makes paths relative to the project root.
- platania_guide/app.py: create_app(settings, catalog, extractor, router) wires dependencies (no
  globals) so tests can pass fakes. Endpoints: GET / (UI), /static, /photos, GET /health
  (catalog + component status), GET /api/config, GET /api/start, POST /chat, POST /transcribe,
  POST /speak, admin endpoints (stage 9).
- platania_guide/schemas.py: API models. ChatRequest {message ≤4000, language Lang|auto, origin_id,
  date, context {last_place_id, party_size, prefs: dict[str, list[str]]}, via_voice, browse
  {place_id, visit_date, offset, wide}}. ChatResponse {id, language, kind answer|clarify|refusal|
  out_of_area|unavailable|error, text, speech, places, route, cost, sources, maps, context, notes,
  followups}. FollowUp {id, question, multi, options[{id, label, selected, send, browse}]}.
- platania_guide/geo.py: geodesic distance (WGS84, Vincenty or Karney), destination_point, within radius.
- platania_guide/text.py: fold() — lower-case, strip accents, transliterate Greek to Latin so
  "Πλατανιά", "Platania" and "platanias" match.
- requirements.txt (pinned), requirements-desktop.txt, pyproject.toml (pytest config).
- tests/conftest.py: settings fixture with rules extractor and a FakeRouter; fixture catalog
  written to tmp_path.

ACCEPTANCE
- `python -m pytest` passes; GET /health returns JSON; the server binds to loopback only.
```
