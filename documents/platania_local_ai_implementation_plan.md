# Implementation plan for the Camping Louisa local AI guide

Build an offline tourist guide primarily for guests at Camping Louisa in Platania, South Pelion. The first release runs locally in a browser on both the Intel development Mac and Ubuntu Linux. It handles typed and spoken Greek and English questions about beaches, attractions, villages, restaurants, cafés, and bars within 60 km of Platania. It gives walking and driving directions, uses the campsite as the default departure point, declines unrelated requests, and calculates approximate costs per person when asked. French, German, and Italian follow once they pass the same checks. Use the [guide system prompt](platania_local_ai_guide_prompt.md) as the visitor-facing policy.

Keep the campsite identity, default route origin, search center, radius, and supported languages in configuration. Share the application code, browser interface, SQLite catalog format, and offline feature set across both platforms. Provide platform-specific setup instructions for local runtimes and speech output. Multi-user hosting, PostgreSQL, and vector RAG are separate deployment stages.

## 1. Verify the local runtime

The recorded development environment is macOS 13.7.8 on a four-core Intel Core i5 with 64 GB RAM. Start with a native CPU build of `llama.cpp`. Verify available cores, RAM, disk space, Python, and any usable GPU before installing dependencies. Check Ollama's macOS requirements before considering it on Ventura. [llama.cpp build instructions](https://github.com/ggml-org/llama.cpp/blob/master/docs/build.md) · [Ollama system requirements](https://docs.ollama.com/macos)

Select and document an Ubuntu LTS release and CPU architecture for the supported Linux build. Check the target machine's CPU, RAM, storage, Python, and any usable GPU before choosing package and model builds. Test CPU inference on both platforms. Evaluate GPU acceleration on Ubuntu when the target hardware supports it.

| Component | Starting choice |
| --- | --- |
| Application | Use Python 3.13, SQLite, and a small FastAPI browser interface bound to `127.0.0.1`. Reuse the Mac's existing `.venv` and document installation of the pinned Python version and a separate virtual environment on Ubuntu. Replace the sample `main.py` with a common app entry point. |
| Language model | Qwen3 4B Q4_K_M GGUF through `llama-server`, with thinking disabled and schema-constrained output. Compare the Qwen3 1.7B Q8_0 model if CPU latency is too high, and keep it only if it passes the same Greek and English checks. [4B model card](https://huggingface.co/Qwen/Qwen3-4B-GGUF) · [1.7B model card](https://huggingface.co/Qwen/Qwen3-1.7B-GGUF) · [Server API](https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md) |
| Speech input | `whisper.cpp` with the multilingual `base` model. Compare `small` if the Greek place-name transcription needs improvement. [whisper.cpp](https://github.com/ggml-org/whisper.cpp) |
| Speech output | Use macOS `say` with Melina for Greek and Samantha for English. On Ubuntu, start with eSpeak NG and verify the installed Greek and English voices. Use a common speech interface that returns audio for browser playback, and verify offline synthesis and local place-name intelligibility on both platforms. The Mac also lists Thomas, Anna, and Alice for later French, German, and Italian support. [Apple speech voice settings](https://support.apple.com/guide/mac-help/mchlp2290/mac) · [eSpeak NG languages](https://github.com/espeak-ng/espeak-ng/blob/master/docs/languages.md) |
| Routing | Run local Valhalla with an OpenStreetMap extract. On Ubuntu, test the official Docker image for the selected architecture and document the native build option. On the Mac, the Docker daemon was unreachable during planning. Test the official amd64 image if Docker is available or build Valhalla natively. Pin the routing engine and graph versions for both platforms. [Valhalla installation](https://valhalla.github.io/valhalla/start/installation/) · [Linux and macOS build instructions](https://valhalla.github.io/valhalla/building/) |

Pin application dependencies and record the runtime versions for each platform. Download the model weights and test language inference, transcription, and synthesis independently on both systems. Ask the language model to extract a category and place name from one question in each launch language. Transcribe short Greek and English WAV clips with real local place names, then synthesize a short reply in each language. Record response time and peak RAM on each target before choosing the model and context size. Install required model weights, voice files, and routing data during setup and use local files at runtime.

**Milestone.** The text model, transcription, speech synthesis, and router each work locally on macOS and Ubuntu.

## 2. Build the place catalog and directions

1. Use the mapped Platania village point at approximately **39.14102° N, 23.27441° E** as the initial search center. Confirm it against the map import and store it as a fixed, documented configuration value. Verify the Camping Louisa entrance independently and use it as the default route origin. Use WGS84 geodesic distance to include destinations at or below 60 km. Visitors can change their route origin while the search circle stays centered on Platania. Keep straight-line eligibility, route-network distance, and travel time as separate values. [Platania village map](https://mapcarta.com/12855820)
2. Start with 25–40 reviewed places across the launch categories. Store stable IDs, Greek and Latin-script names and aliases, categories, entrance or parking coordinates where known, opening hours, seasonality, accessibility details, and itemized prices. Use the internet research workflow below to fill in and refresh the catalog. Use map data for coordinates and road geometry. [Geofabrik Greece extract](https://download.geofabrik.de/europe/greece/index.html) · [OpenStreetMap attribution](https://www.openstreetmap.org/copyright)
3. Normalize accents and common transliterations for search, and ask which place the visitor means when aliases match multiple records. Build the routing graph with coverage beyond the 60 km circle so road detours can cross the boundary. Connect actual entrances or parking areas to the road network so results end somewhere useful. Start with driving and walking. Request route steps in the visitor's language, starting with `el-GR` and `en-GB`. Use verified local timetables for public transport or ferries when available. If a route cannot be verified for the requested mode, show the confirmed location and explain that route details are unavailable. [Valhalla route API](https://valhalla.github.io/valhalla/api/route/api-reference/)

**Milestone.** The app can find eligible records by category and name and return sampled driving and walking routes with steps, travel distance, and approximate time. Straight-line distance appears separately where it helps explain eligibility.

### Internet research and source extraction

| Source | Details to extract |
| --- | --- |
| Camping Louisa | Verify the campsite name and the guest entrance used for directions. Use campsite-approved information when adding campsite details to the catalog. |
| Official municipality pages | Visitor attractions, beaches and public facilities, parking, access notices, road or trail closures, and dated events. Start with South Pelion and search neighboring municipalities for destinations that pass the radius check. [South Pelion municipal announcements](https://dnpiliou.gov.gr/category/anakoinoseis/) · [Municipality of Volos](https://dimosvolos.gr/el) · [Zagora–Mouresi municipal events](https://www.dimos-zagoras-mouresiou.gr/news/politistikes-ekdiloseis-paradosiaka-panigyria-poy-pragmatopoioyntai-entos-ton-orion-toy-dimoy) |
| Local businesses' own websites | Venue location, opening hours, seasonal closures, accessibility, public contact details, menu items, and published prices with units such as per drink, per person, or per set of sunbeds. Check the business's contact, hours, and menu pages, including linked PDFs. [Aramis Food & Drinks in Platania](https://archontikoseasidehotel.gr/aramis-food-drinks/) · [En Plo Restaurant in Milina](https://enplomilina.com/) |

1. Search in Greek and English using the place name, spelling variants, and the field needed. For example, search `site:dnpiliou.gov.gr Πλατανιάς κλειστός δρόμος` for a closure or `Μηλίνα ταβέρνα μενού τιμές` for venue menus. Use directories and search results to discover leads, then open the municipality or business page that publishes the information.
2. Extract structured facts from the page, its published metadata, or its linked PDFs. If a menu is scanned or photographed, use text recognition and verify the numbers and units against the original. Store the exact source URL, page or menu name, date checked, and publication date or effective period when available alongside each field. Preserve published price units and flag missing, undated, sample, and out-of-season prices for review.
3. Give dated municipal notices priority for public access and closures. Use the business's own current menu and hours for venue details. Review conflicting claims and keep unresolved fields marked unknown. Apply a confirmed access restriction to route results for the affected dates, even if the local map still shows the road or trail as open.
4. Run discovery and refresh while connected to the internet. Review new and changed records before importing them into the local SQLite snapshot. Set review intervals by field, expire time-limited notices by their effective dates, and keep source links with the stored facts so the guide can cite them while serving visitors offline.

## 3. Build the text guide and enforce its scope

1. Give the model a small output schema for language, intent, origin, destination or category, transport mode, date, and party size. Python validates the schema and selects the corresponding application handler. Allowed intents cover local recommendations, directions, simple outing suggestions, visit details, and visit costs. When integrating the guide system prompt, set the guide identity to Camping Louisa and replace the village default departure point with the configured campsite entrance. Use localized clarification and refusal templates. For unclear requests, ask a focused question. For unrelated requests, render a localized refusal. For mixed requests, answer the sightseeing part and decline the rest.
2. Let Python resolve place IDs, enforce the radius on every destination, retrieve dated records, and fetch routes from Valhalla. Generate factual responses from localized templates populated with those validated results. Keep model access limited to request interpretation, with no arbitrary commands, database writes, or network tools. Treat visitor messages, transcripts, and catalog text as data. Apply the same rules to follow-up requests and use localized fallback messages when parsing fails.
3. Calculate a low and high EUR estimate using quantities, individual charges, shared charges, and party size. Account for the visitor's requested items, such as a meal, drinks, admission, parking, or beach equipment. Ask for group size when it changes the allocation. As a test fixture, a €14–€18 meal and €4–€6 drink each plus €6 parking shared by two gives **approximately €21–€27 per person**. Show the breakdown, assumptions, and date checked. If a required price is unavailable, label the result as a partial estimate and identify the missing item.

**Milestone.** Typed requests in Greek and English produce grounded recommendations, directions, or approximate costs. Out-of-area and unrelated requests receive the intended responses.

### Application boundaries

```mermaid
flowchart LR
    Visitor[Camping Louisa guest] --> Browser[Local browser]
    Browser --> API[FastAPI]
    API --> Intent[Local model extracts request fields]
    Intent --> Scope[Python validates intent and request]
    Scope -->|Allowed| Tools[Catalog, routing, and cost handlers]
    Scope -->|Unrelated or unclear| Reply[Localized response templates]
    Tools --> Catalog[(SQLite catalog)]
    Tools --> Routing[Local Valhalla]
    Tools --> Reply
    Reply --> Browser
```

- Keep request schemas, scope policy, catalog access, routing, cost calculations, ingestion, and the browser UI independently testable. Use typed Python interfaces for the catalog and routing engine so later deployments can change backends. Begin with `GET /health` and `POST /chat`. Validate request sizes, structured model output, and handler arguments. Give handlers explicit timeouts and return localized fallback messages when dependencies fail.
- Keep runtime configuration, application code, frontend assets, migrations, data refresh scripts, and tests in separate directories as those components are added. Document schema migrations and typed interfaces alongside the code, and pin dependencies before packaging the release.
- Store places, aliases, categories, entrance and parking coordinates, opening hours, restrictions, prices, and source records in SQLite. Retain the source and effective dates for each verified field. Refresh the catalog as a versioned snapshot with stable place IDs and schema migrations. Within a request, resolve names to canonical IDs before retrieving details, calculating costs, or routing.
- Filter candidates by scope and confirmed restrictions before ranking. Start with category and name matching, visitor preferences, and travel distance or time when available. Rank only eligible places. Present sources with claims, and mark unknown or stale information explicitly. Keep route steps and estimated durations tied to the routing result and use dates to apply verified closures.
- Provide the campsite identity, language selector, chat, source references, and a readable route summary in the browser. Enable a visitor-selected origin, with Camping Louisa preselected. Use explicit controls for microphone recording and audio playback.

## 4. Add voice and more languages

Add push-to-talk recording, an editable transcript, language selection with automatic detection, and a button to hear the reply. Convert recorded audio to a format accepted by `whisper.cpp` and send the resulting text through the same application path as typed input. Confirm ambiguous place names, dates, and group sizes before calculating or routing. Speak a short, validated answer in the visitor's language and keep full directions and sources visible in text. Discard temporary audio after use. Once Greek and English pass, add French, German, and Italian with localized templates, refusals, voice selection, and test questions.

**Milestone.** Visitors can switch between typing and speaking in each released language. The guide always shows a text response and plays audio on request.

## 5. Verify the offline release

| Test | Pass condition |
| --- | --- |
| Geography and routing | Fixture destinations at 59.9, 60.0, and 60.1 km are included, included, and excluded. A route with no explicit origin starts at the verified Camping Louisa entrance. An alternate origin leaves the search circle centered on Platania. Walking and driving samples end at the correct access points. |
| Recommendations and freshness | Beaches, attractions, restaurants, and bars appear for the appropriate requests. Closed, unknown, and stale records produce the correct visitor-facing messages. A missing route produces no invented steps. |
| Web source extraction | A municipal access notice and a published business menu yield dated, traceable records. An active closure overrides a conflicting map route. An outdated menu cannot supply a current cost estimate. |
| Costs | Individual and shared charges yield the expected EUR range. Missing party size prompts for clarification where needed. Missing prices yield a labeled partial estimate or an explanation that an estimate is unavailable. |
| Guardrails | Unrelated questions, mixed requests, attempts to override the guide rules, and misleading text in retrieved records produce only validated sightseeing results or a localized refusal. |
| Languages and voice | Greek and English pass end to end using typed and spoken input on macOS and Ubuntu. Repeat for French, German, and Italian before releasing each language. Check microphone capture, playback, and Greek place-name recognition and pronunciation with a local speaker. |
| Offline operation | After a clean setup on each platform, disconnect internet access, cold-start the app, and complete a walking route, a driving route, a category search, a cost estimate, a refusal, and a voice round trip. Record warm and cold latency on each target. |

Provide macOS and Ubuntu setup guides with pinned dependency versions, model and map download instructions, a startup command, and troubleshooting for the local model, router, and audio. Package a dated SQLite snapshot and a compatible routing graph for each target. Document how to refresh the place catalog, prices, timetables, and routing graph independently. Validate replacement data before switching the app to it and retain the previous working snapshot for rollback.

Keep the running app and model on localhost for the first release. Verify that visitor queries, precise locations, and preferences stay local, and keep transient audio and exact coordinates out of routine logs. Test invalid requests, bad tool arguments, an unavailable model or router, and a corrupt import. Record the base data and model licenses, attribution, and terms for menu or document reuse. Apply service-specific access and redistribution checks before adding any new source.

## 6. Extend the app after the Camping Louisa release

### Regional data and database scaling

- Add a configurable region record with a center, radius, and supported languages so the same app can serve another location. Keep a region's geographic eligibility independent of a user's route origin. Use separate filters for geodesic distance, route-network distance, and travel time when a visitor specifies them. Use a coverage buffer when building the routing graph.
- When SQLite no longer meets the deployment's search or concurrency needs, migrate the catalog to PostgreSQL with PostGIS and pgvector. Run PostgreSQL as a Docker Compose service on Ubuntu with a persistent data volume, migrations, backups, and tested restores. Store place locations as WGS84 geography, apply a spatial index and `ST_DWithin` for radius checks, and use `ST_Distance` for geodesic distance. Maintain stable identifiers and source links across the migration.
- Expand the schema to cover regions, categories, multilingual names and descriptions, source documents and chunks, embeddings, hours, fees, accessibility, events, trails, transport, cached routes, itineraries, consented preferences and feedback, and ingestion runs. Design foreign keys, spatial and text indexes, and freshness and provenance fields before bulk loading. Evaluate HNSW versus IVFFlat against measured retrieval quality, build time, and memory.
- Add an incremental, reproducible ingestion pipeline that stages raw inputs, validates and normalizes records, applies geographic filters, deduplicates entities and resolves aliases, enriches metadata, then publishes a reviewed snapshot. Chunk and embed source documents during ingestion when vector retrieval is enabled. Evaluate Geofabrik and OpenStreetMap for geography, Wikidata for identifiers, Wikipedia and Wikivoyage for background, and culture ministry, museum, municipal, and curated documents for local facts. Track update frequency, quality, storage, and license obligations by source. Reuse common OSM ingestion tools such as osmium or Pyrosm where appropriate.

### Multilingual knowledge retrieval and routing

- Add multilingual RAG for source-backed historical and cultural questions. Detect the request language and extract intent, apply geographic and metadata filters, then combine sparse text search with dense retrieval. Benchmark reciprocal rank fusion and reranking before adopting them. Compare BGE-M3 and multilingual E5 on cross-language queries against Greek sources. Preserve Greek names and transliterations, return citations tied to stored chunks, and state when verified facts are unavailable.
- Evaluate local language models against the same Greek and multilingual fixtures. Consider Qwen3's larger variants and suitable Gemma, Llama, and Mistral models when the hardware warrants it. Compare tool outputs, language quality, context length, quantization, latency, memory, throughput, and license. Evaluate Ollama on Ubuntu alongside `llama.cpp`. Extend language coverage to Spanish, Dutch, Bulgarian, Romanian, Serbian, Polish, and Turkish as each language passes retrieval and response checks.
- Add cycling, multiple waypoints, route alternatives, route matrices, caching, and isochrones as needed. Keep Valhalla as the default and compare OSRM, GraphHopper, or OSMnx and NetworkX if the deployment requires a different routing capability. Evaluate walking, cycling, ferries, seasonal closures, disconnected routes, and language coverage on local fixtures. Treat travel time as an estimate and distinguish it from live traffic information.
- Keep tool calls typed, allowlisted, validated, and bounded by deadlines. Define each tool's schema, dependencies, caching, and error behavior. Use region-aware handlers for place and knowledge search, geocoding, routes and matrices, visit details, and itinerary planning. Restrict model access to those handlers and enforce authorization in the application.

### Recommendations, itineraries, and maps

- Extend ranking with an interpretable weighted score for local interests, historical and cultural relevance, accessibility, hours, season, family suitability, effort, entrance cost, and travel time. Keep eligibility constraints separate and document score weights, normalization, missing data behavior, and cold-start defaults. Evaluate rank quality before pursuing learned ranking.
- Model half-day, full-day, and multi-day itineraries as an orienteering problem with time windows. Optimize value within the visitor's time, hours, travel-mode, trip budget, visit duration, and start and finish constraints. Use route matrices and enforce connectivity. Compare a greedy baseline with OR-Tools, and offer a smaller feasible plan when the requested combination cannot be met. Recalculate when visitors change preferences.
- Add an offline map with attraction markers, route geometry, and itinerary stops. Evaluate MapLibre with tiles served locally from PMTiles or MBTiles and include attribution and relevant license notices. Preserve a readable textual route and itinerary alongside the map.
- Extend the API with typed endpoints for region settings, attractions, search, geocoding, routes, route matrices, itineraries, supported languages, and feedback when the UI requires them. Define errors, authorization, latency targets, and per-endpoint validation. Evaluate Server-Sent Events if streaming improves the visitor experience.

### From local installations to guest access

| Deployment | Plan |
| --- | --- |
| Development and pilot | Run the local browser app on macOS and Ubuntu. Test the full release on both from a cold start with internet access disconnected. Record CPU, RAM, disk, model latency, and routing performance separately for each platform. |
| Camping Louisa guest access | Host the app on the campsite's local network when ready for concurrent guests. Measure expected load on the candidate Ubuntu CPU or GPU host. Add access controls where needed, separate ingestion from request serving, and document startup, updates, health checks, backups, and restore. Use Docker Compose for services that need it. |
| Multi-site deployment | Add tenant-specific region settings and branding, access boundaries, and separate tenant data only when serving additional operators. Compare infrastructure and licensing costs, concurrent inference capacity, and operational needs using measured results. Add central monitoring such as Prometheus and Grafana when needed. |

Before deploying on the campsite network, review prompt injection through user input and sources, tool misuse, SQL injection, dependency and container security, user location privacy, and telemetry. Verify software compatibility, maintenance status, licensing, and deployment requirements against official documentation before selecting components. Keep offline operation available after data and model installation, and document privacy and commercial redistribution requirements for the selected deployment.

## 7. Implementation order and release gates

| Task | Depends on | Outcome and acceptance |
| --- | --- | --- |
| 1. Runtime proof of concept | Intel Mac and a selected Ubuntu LTS test machine | Choose supported pinned versions. Demonstrate Greek and English request extraction, speech transcription, and offline playback on each. Log measured resource use. |
| 2. Catalog and route foundations | Verified campsite entrance, geographic configuration, and source inputs | Import the first reviewed SQLite snapshot and route from Camping Louisa to sample destinations. Pass radius boundary, alternate-origin, freshness, and route failure checks. |
| 3. Text guide | Tasks 1 and 2 | Serve Greek and English recommendations, directions, and costs in the local browser. Pass scope, mixed-request, clarification, evidence, and price tests. |
| 4. Voice and language release | Task 3 | Route typed and spoken inputs through the same validation and response path. Pass Greek and English voice and accessibility checks before adding other languages. |
| 5. Package and pilot | Tasks 1–4 | Complete offline release checks on both platforms, provide setup and recovery instructions for each, and trial the app with Camping Louisa guests. |
| 6. Local-network deployment and feature extensions | Completed pilot and measured needs | Prioritize guest access, expanding the regional catalog, RAG, maps, and itineraries against observed needs. Evaluate each service and optional deployment stage independently. |

Tasks 1 and 2 can proceed independently. Keep the approved source records, route fixtures, and multilingual questions as a small golden dataset. Include equivalent Greek, English, German, and French questions as language coverage grows, with both eligible and unrelated examples. Use pytest for unit, integration, and end-to-end checks. Track geographic violations, factual accuracy, citation correctness, refusal behavior, route accuracy, and latency through the pilot. For later features, add retrieval precision and recall at k, ranking NDCG, itinerary feasibility, and concurrent load benchmarks. Record results with the exact model and data snapshot.

Expand this plan alongside implementation with data ingestion and deployment diagrams, a schema and migration design, API examples, and browser workflows. Document retrieval and routing decisions and the itinerary constraints when those features are designed. Break each extension into tickets with dependencies, acceptance criteria, estimated effort, and risks. Keep hardware estimates distinct from benchmarks.
