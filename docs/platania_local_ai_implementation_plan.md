# Camping Louisa implementation roadmap

The current app is a single-device guide for Camping Louisa in Platania, South Pelion. The local browser and desktop kiosk use the same FastAPI application. Deployment to an entire campsite network remains a future stage. [Current architecture](architecture.md)

## Implemented

| Area | Current design |
| --- | --- |
| Local stack | Python 3.12+, FastAPI, SQLite, Qwen3 4B Q4_K_M via llama.cpp, local Valhalla, and whisper.cpp with the multilingual base model. The shipped settings disable optional speech output. |
| Application boundary | Qwen3 extracts structured request fields. Python resolves places, enforces scope, plans routes and outings, calculates costs, and renders answers. Keyword rules can serve requests if local model extraction fails. |
| Catalog | Version 13 supports place and source records, prices, hours, notices, photos, ratings, menus, trails, activities, rentals, events, and dated transport connections. Beach establishment evidence is linked to the reply. A beach without listed establishments gets a current-road-conditions notice. |
| Guest UI | Ten configured languages, a home topic wizard, animated e-receptionist with reduced-motion fallback, on-screen keyboard, editable voice transcripts when speech input is available, and Previous navigation bounded by the home screen. Follow-up choices page results, adjust preferences, and open details. |
| Day trips | Round trips start and finish at the campsite. The planner uses visit and route times, a mode and date, interests, requested stops, overall driving limits, and a separate first-leg maximum. It varies suitable stops within those constraints. Island ideas are separate from timed mainland plans. |
| Operations | Loopback launchers, optional desktop kiosk mode, operator settings and logs, staged catalog publishing, and rollback. The model, speech, and routing dependencies run locally after setup. |

## Release work

1. **Verify locations and catalog coverage.** Check the configured Platania centre against the map import and confirm the campsite guest entrance and commonly used access points. Publish and review a guest catalog with current notices, hours, prices, and source references. The repo still includes a development seed.
2. **Verify each target.** Run the automated suite, evaluate extraction with the installed model, and check real walking and driving routes, itineraries, and microphone capture. Record the platform, runtime versions, and warm and cold latency. Validate configured voices if playback is enabled.
3. **Run an offline pilot.** Test the browser and kiosk after a cold start with internet disconnected. Verify kiosk recovery, update and rollback instructions, photo credits, source links, and the distinction between local answers and external map or image links.
4. **Review privacy and redistribution.** Confirm loopback binding, guest-message logging settings, temporary audio handling, and reuse terms for model weights, maps, and catalog assets before packaging.

Use the [release checklist](release-checklist.md) for acceptance cases, the [catalog research guide](data-refresh.md) for sources and updates, and the [visitor policy](platania_local_ai_guide_prompt.md) for the application boundary.

## Future extensions

### Regional data and database scaling

- Add a configurable region record with a center, radius, and supported languages so the same app can serve another location. Keep a region's geographic eligibility independent of a user's route origin. Use separate filters for geodesic distance, route-network distance, and travel time when a visitor specifies them. Use a coverage buffer when building the routing graph.
- When SQLite no longer meets the deployment's search or concurrency needs, migrate the catalog to PostgreSQL with PostGIS and pgvector. Run PostgreSQL as a Docker Compose service on Ubuntu with a persistent data volume, migrations, backups, and tested restores. Store place locations as WGS84 geography, apply a spatial index and `ST_DWithin` for radius checks, and use `ST_Distance` for geodesic distance. Maintain stable identifiers and source links across the migration.
- Expand the schema to cover regions, categories, multilingual names and descriptions, source documents and chunks, embeddings, hours, fees, accessibility, events, trails, transport, cached routes, itineraries, consented preferences and feedback, and ingestion runs. Design foreign keys, spatial and text indexes, and freshness and provenance fields before bulk loading. Evaluate HNSW versus IVFFlat against measured retrieval quality, build time, and memory.
- Add an incremental, reproducible ingestion pipeline that stages raw inputs, validates and normalizes records, applies geographic filters, deduplicates entities and resolves aliases, enriches metadata, then publishes a reviewed snapshot. Chunk and embed source documents during ingestion when vector retrieval is enabled. Evaluate Geofabrik and OpenStreetMap for geography, Wikidata for identifiers, Wikipedia and Wikivoyage for background, and culture ministry, museum, municipal, and curated documents for local facts. Track update frequency, quality, storage, and license obligations by source. Reuse common OSM ingestion tools such as osmium or Pyrosm where appropriate.

### Multilingual knowledge retrieval and routing

- Add multilingual RAG for source-backed historical and cultural questions. Detect the request language and extract intent, apply geographic and metadata filters, then combine sparse text search with dense retrieval. Benchmark reciprocal rank fusion and reranking before adopting them. Compare BGE-M3 and multilingual E5 on cross-language queries against Greek sources. Preserve Greek names and transliterations, return citations tied to stored chunks, and state when verified facts are unavailable.
- Evaluate local language models against the same Greek and multilingual fixtures. Consider Qwen3's larger variants and suitable Gemma, Llama, and Mistral models when the hardware warrants it. Compare tool outputs, language quality, context length, quantization, latency, memory, throughput, and license. Evaluate Ollama on Ubuntu alongside `llama.cpp`. Evaluate Spanish and Turkish as additional languages. Benchmark cross-language retrieval in the ten languages already configured.
- Add cycling, multiple waypoints, route alternatives, route matrices, caching, and isochrones as needed. Keep Valhalla as the default and compare OSRM, GraphHopper, or OSMnx and NetworkX if the deployment requires a different routing capability. Evaluate walking, cycling, ferries, seasonal closures, disconnected routes, and language coverage on local fixtures. Treat travel time as an estimate and distinguish it from live traffic information.
- Keep tool calls typed, allowlisted, validated, and bounded by deadlines. Define each tool's schema, dependencies, caching, and error behavior. Use region-aware handlers for place and knowledge search, geocoding, routes and matrices, visit details, and itinerary planning. If a future design gives the model tool access, restrict it to those handlers and enforce authorization in the application.

### Recommendations, itineraries, and maps

- Extend ranking with an interpretable weighted score for local interests, historical and cultural relevance, accessibility, hours, season, family suitability, effort, entrance cost, and travel time. Keep eligibility constraints separate and document score weights, normalization, missing data behavior, and cold-start defaults. Evaluate rank quality before pursuing learned ranking.
- Extend the current single-day planner with exact visit windows and multi-day itineraries. Model those additions as an orienteering problem where useful. Optimize value within the visitor's time, hours, travel-mode, trip budget, visit duration, and start and finish constraints. Use route matrices and enforce connectivity. Compare the current bounded greedy planner with OR-Tools on route quality, runtime and the number of feasible stops. Recalculate when visitors change preferences.
- Add an offline map with attraction markers, route geometry, and itinerary stops. Evaluate MapLibre with tiles served locally from PMTiles or MBTiles and include attribution and relevant license notices. Preserve a readable textual route and itinerary alongside the map.
- Extend the API with typed endpoints for region settings, attractions, search, geocoding, routes, route matrices, itineraries, supported languages, and feedback when the UI requires them. Define errors, authorization, latency targets, and per-endpoint validation. Evaluate Server-Sent Events if streaming improves the visitor experience.

### From local installations to guest access

| Deployment | Plan |
| --- | --- |
| Development and pilot | Run the local browser app on macOS and Ubuntu. Test the full release on both from a cold start with internet access disconnected. Record CPU, RAM, disk, model latency, and routing performance separately for each platform. |
| Camping Louisa guest access | Host the app on the campsite's local network when ready for concurrent guests. Measure expected load on the candidate Ubuntu CPU or GPU host. Add access controls where needed, separate ingestion from request serving, and document startup, updates, health checks, backups, and restore. Use Docker Compose for services that need it. |
| Multi-site deployment | Add tenant-specific region settings and branding, access boundaries, and separate tenant data only when serving additional operators. Compare infrastructure and licensing costs, concurrent inference capacity, and operational needs using measured results. Add central monitoring such as Prometheus and Grafana when needed. |

Before deploying on the campsite network, review prompt injection through user input and sources, tool misuse, SQL injection, dependency and container security, user location privacy, and telemetry. Verify software compatibility, maintenance status, licensing, and deployment requirements against official documentation before selecting components. Keep offline operation available after data and model installation, and document privacy and commercial redistribution requirements for the selected deployment.
