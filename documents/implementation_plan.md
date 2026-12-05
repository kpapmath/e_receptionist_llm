# Project: Local Multilingual AI Sightseeing and Navigation Platform

## 1. Role and objective

Act as a Senior AI Architect, Geospatial Engineer, Machine Learning Engineer and Python Software Architect.

Design a comprehensive, production-oriented implementation plan for a locally hosted, multilingual AI tourism assistant that provides personalized sightseeing recommendations, historical and cultural information, optimized itineraries and accurate navigation directions within a configurable radius of a predefined geographical location.

Do not implement the application yet. First, produce a detailed technical implementation plan, evaluate architectural alternatives and identify dependencies, risks, hardware requirements and development milestones.

## 2. Project requirements

The application must:

- Run an open-source large language model locally.
- Operate without mandatory paid external AI or mapping APIs.
- Support fully offline operation after the initial data acquisition and model installation.
- Support multiple languages without training separate language models.
- Provide accurate sightseeing recommendations within a configurable geographical radius, initially 60 km.
- Support multiple reference locations without requiring changes to the core application.
- Retrieve verified historical, cultural and geographical information.
- Generate personalized sightseeing itineraries.
- Calculate accurate driving, walking and cycling routes.
- Display attractions, routes and geographical information on interactive maps.
- Minimize hallucinations through Retrieval-Augmented Generation (RAG) and deterministic tools.
- Be modular, scalable, maintainable and suitable for future commercial deployment.

Use Volos, Greece, and the surrounding Pelion and Thessaly regions as the initial proof-of-concept geographical area. Do not hardcode this location into the application.

## 3. Development environment

The developer has a strong background in Python, SQL, mathematics, machine learning, statistical modelling, quantitative research and data engineering.

Target environment:

- Ubuntu Linux
- Python
- Docker and Docker Compose
- Git
- CPU and optional GPU inference

Inspect the current repository and available system resources, where accessible, before proposing the final architecture.

Evaluate:

- CPU architecture and available cores.
- Available RAM.
- GPU model and VRAM.
- Available storage.
- Installed Python version.
- Existing software and dependencies.
- Existing repository structure.

Do not assume hardware specifications that cannot be verified.

## 4. Proposed technology stack

Evaluate the following initial technology stack and recommend alternatives where technically justified.

| Component | Proposed technology |
|---|---|
| Local LLM inference | Ollama |
| Multilingual LLM | Qwen3 4B, 8B or 14B |
| Multilingual embeddings | BGE-M3 |
| Relational database | PostgreSQL |
| Geospatial database | PostGIS |
| Vector search | pgvector |
| Geographic data | OpenStreetMap |
| Geographic data processing | OSMnx, Pyrosm, osmium, GeoPandas |
| Routing engine | Valhalla |
| Geocoding | Nominatim |
| Knowledge retrieval | Custom RAG pipeline |
| Optimization | Google OR-Tools |
| Backend | FastAPI |
| Prototype frontend | Streamlit |
| Production frontend | React or equivalent |
| Interactive maps | MapLibre GL JS |
| Offline map storage | PMTiles or MBTiles |
| Speech recognition | Whisper or faster-whisper |
| Speech synthesis | Piper or another multilingual local TTS engine |
| Configuration | YAML and Pydantic Settings |
| Testing | pytest |
| Deployment | Docker Compose |
| Monitoring | Prometheus and Grafana |

Verify current software compatibility, maintenance status, licensing restrictions and deployment requirements using official documentation when available.

Distinguish between essential MVP components and optional production components.

Avoid unnecessary infrastructure complexity.

## 5. System architecture

Design a modular architecture containing the following subsystems:

1. User interface.
2. API gateway and application backend.
3. Conversation and session management.
4. Language detection and multilingual processing.
5. Local LLM inference.
6. Intent classification and structured request extraction.
7. Tool-calling and orchestration layer.
8. Geographic filtering.
9. Semantic and keyword-based retrieval.
10. Knowledge database.
11. Geocoding service.
12. Route calculation.
13. Attraction recommendation and ranking.
14. Itinerary optimization.
15. Interactive map rendering.
16. Data acquisition and validation.
17. Monitoring and evaluation.
18. Administration and regional configuration.

Provide Mermaid diagrams for:

- High-level system architecture.
- Component interactions.
- Data ingestion pipeline.
- User request lifecycle.
- RAG retrieval pipeline.
- Route calculation workflow.
- Itinerary optimization workflow.
- Deployment architecture.

Clearly define which tasks should be performed by the LLM and which should be handled deterministically by Python, SQL, routing engines or optimization algorithms.

The LLM must never independently invent coordinates, opening hours, route distances, travel durations or historical facts.

## 6. Geographic scope and spatial processing

Design a configurable geographic region with:

```yaml
region:
  name: Volos
  country: Greece
  latitude: 39.3610
  longitude: 22.9420
  radius_km: 60
```

Support three independent geographic constraints:

- Straight-line geographical distance.
- Actual road-network distance.
- Estimated travel time.

Explain the mathematical and computational differences between these approaches.

Design a spatial search implementation using:

- WGS84 coordinates.
- Geodesic distance.
- PostGIS geography types.
- ST_DWithin.
- ST_Distance.
- Spatial indexes.
- Routing matrices.
- Isochrones.

Distinguish the fixed sightseeing-region reference point from the user's current location and route origin.

Define how attractions located outside the configured region will be excluded.

Ensure that the routing graph covers a sufficiently large surrounding area to permit valid routes that temporarily extend beyond the sightseeing boundary.

## 7. Data acquisition and engineering

Design a reproducible ETL pipeline using the following potential sources:

- OpenStreetMap.
- Geofabrik regional extracts.
- Wikidata.
- Wikipedia.
- Wikivoyage.
- Official government tourism websites.
- Ministry of Culture websites.
- Municipal tourism information.
- Museum websites.
- Manually curated local tourism documents.

The attraction database should include:

- Archaeological sites.
- Museums.
- Historical monuments.
- Castles.
- Churches and monasteries.
- Traditional villages.
- Beaches.
- Lakes.
- Mountains.
- Hiking trails.
- Nature reserves.
- Scenic viewpoints.
- Restaurants and cafes.
- Parking facilities.
- Tourist information centers.
- Public transportation facilities.
- Accessibility information.

For each data source, specify:

- Available information.
- Data acquisition methodology.
- API or download mechanism.
- Licensing requirements.
- Attribution requirements.
- Data freshness.
- Data quality limitations.
- Expected storage requirements.
- Update frequency.
- Potential operational costs.

Design a pipeline containing:

1. Raw data ingestion.
2. Schema validation.
3. Data cleaning.
4. Geographic filtering.
5. Entity resolution.
6. Deduplication.
7. Metadata enrichment.
8. Document chunking.
9. Embedding generation.
10. Database loading.
11. Data quality monitoring.

Evaluate a Bronze, Silver and Gold data architecture.

The pipeline must support incremental updates, idempotent execution, dataset versioning and reproducibility.

Do not assume that every public website permits unrestricted scraping or commercial reuse.

## 8. Database design

Design a PostgreSQL database using PostGIS and pgvector.

Provide an entity-relationship diagram and proposed SQL schemas for:

- Regions.
- Attractions.
- Attraction categories.
- Multilingual attraction names.
- Attraction descriptions.
- Source documents.
- Document chunks.
- Vector embeddings.
- Opening hours.
- Admission fees.
- Accessibility information.
- Events.
- Hiking trails.
- Transportation information.
- Route cache.
- User preferences.
- Itineraries.
- User feedback.
- Data provenance.
- Data ingestion runs.

For each table, define:

- Columns and data types.
- Primary and foreign keys.
- Constraints.
- Spatial indexes.
- Vector indexes.
- Relevant SQL indexes.
- Data validation rules.

Evaluate HNSW versus IVFFlat indexing.

Explain how to combine spatial constraints, metadata filtering, full-text search and vector similarity search efficiently.

## 9. Multilingual AI strategy

The initial supported languages should include:

- Greek.
- English.
- German.
- French.
- Italian.
- Spanish.
- Dutch.
- Bulgarian.
- Romanian.
- Serbian.
- Polish.
- Turkish.

Evaluate local multilingual LLMs, including suitable models from the Qwen, Gemma, Llama and Mistral families.

Compare candidate models based on:

- Multilingual capabilities.
- Greek-language performance.
- Instruction following.
- Tool-calling reliability.
- Structured JSON output.
- Context length.
- Model size.
- Quantization.
- RAM and VRAM requirements.
- Inference latency.
- Commercial licensing.
- Hallucination rates.
- Concurrent request handling.

Evaluate multilingual embedding models, including BGE-M3 and multilingual E5.

Recommend an initial model and embedding configuration based on actual hardware availability.

Design a multilingual retrieval system that can retrieve Greek-language documents using queries submitted in other languages.

Preserve original geographical names alongside translated or transliterated names.

Do not assume equivalent retrieval and generation performance across all supported languages.

## 10. Retrieval-Augmented Generation

Design a production-oriented RAG pipeline incorporating:

- Query understanding.
- Language detection.
- Query rewriting.
- Intent extraction.
- Metadata filtering.
- Spatial filtering.
- Dense vector retrieval.
- Sparse retrieval.
- Hybrid search.
- Reciprocal rank fusion.
- Reranking.
- Context construction.
- Source attribution.
- Structured output.
- Hallucination prevention.

Evaluate whether frameworks such as LangChain, LlamaIndex or Haystack are necessary, or whether a lightweight custom Python implementation would be preferable.

Specify document chunking strategies, embedding batch sizes, retrieval parameters, reranking methodologies and context-window management.

The assistant must explicitly communicate uncertainty when verified information is unavailable.

Every factual recommendation should be traceable to its underlying sources.

## 11. Tool-calling architecture

Design deterministic tools that the local LLM can invoke.

Potential tools include:

```python
search_attractions()
get_attraction_details()
search_historical_information()
geocode_location()
reverse_geocode_location()
calculate_distance()
calculate_route()
calculate_travel_time()
get_route_matrix()
get_opening_hours()
get_accessibility_information()
generate_itinerary()
optimize_itinerary()
```

For each tool, specify:

- Purpose.
- Input schema.
- Output schema.
- Pydantic validation model.
- Error handling.
- Timeout policy.
- Caching strategy.
- Data dependencies.
- Security constraints.

Design an orchestration layer that validates LLM-generated tool requests before execution.

Prevent arbitrary SQL execution, arbitrary shell commands and unrestricted network requests originating from model output.

## 12. Routing and navigation

Evaluate:

- Valhalla.
- OSRM.
- GraphHopper.
- OSMnx and NetworkX.

Recommend a locally hosted routing engine based on functionality, installation complexity and multilingual support.

Support:

- Driving routes.
- Walking routes.
- Cycling routes.
- Multiple waypoints.
- Distance matrices.
- Estimated travel durations.
- Alternative routes.
- Turn-by-turn instructions.
- Route geometries.
- Isochrones.
- Route caching.

Explain how to build a routing graph from OpenStreetMap PBF extracts.

Distinguish static travel-time estimates from real-time traffic information.

Define how the system should handle unavailable routes, disconnected road networks, ferries, seasonal road closures and inaccessible attractions.

Navigation instructions must originate from the routing engine rather than being fabricated by the LLM.

## 13. Recommendation and ranking engine

Design a personalized attraction ranking algorithm.

Consider the following factors:

- Semantic relevance.
- Geographic distance.
- Travel time.
- Tourist interests.
- Popularity.
- Historical importance.
- Cultural importance.
- Accessibility.
- Entrance cost.
- Opening hours.
- Seasonal suitability.
- Available time.
- Family suitability.
- Physical difficulty.
- Transportation mode.

Start with an interpretable weighted scoring model:

S(i) = sum of weighted normalized attraction features minus travel and cost penalties.

Provide:

- Mathematical formulation.
- Feature definitions.
- Normalization methods.
- Missing-value handling.
- Weight selection.
- Cold-start strategy.
- Sensitivity analysis.
- Ranking evaluation metrics.

Evaluate future extensions using:

- Learning to Rank.
- XGBoost ranking.
- LightGBM ranking.
- Bayesian preference estimation.
- Contextual bandits.
- Collaborative filtering.

Separate deterministic eligibility constraints from probabilistic preference scores.

## 14. Itinerary optimization

Formulate personalized itinerary generation as an Orienteering Problem with Time Windows.

Define:

- Decision variables.
- Objective function.
- Geographic constraints.
- Time-budget constraints.
- Travel-time constraints.
- Opening-hour constraints.
- Visit-duration constraints.
- Budget constraints.
- Transportation constraints.
- Route connectivity.
- Starting and finishing locations.
- Subtour elimination.

Evaluate:

- Mixed Integer Linear Programming.
- Constraint programming.
- Google OR-Tools.
- Greedy heuristics.
- Local search.
- Metaheuristics.
- Multi-objective optimization.

Provide the complete mathematical formulation using LaTeX.

Support half-day, full-day and multi-day itineraries.

Allow the user to modify preferences and dynamically regenerate an itinerary.

Define fallback behavior when no feasible itinerary exists.

## 15. User interface

Design an initial Streamlit application and a future production web interface.

The application should provide:

- Multilingual chat.
- Language selection.
- Configurable reference location.
- Geographic radius selection.
- Interactive offline map.
- Attraction markers.
- Attraction categories.
- Transportation selection.
- Time-budget selection.
- Tourist preference selection.
- Personalized recommendations.
- Route visualization.
- Turn-by-turn directions.
- Itinerary timeline.
- Historical information.
- Source references.
- Accessibility filters.
- Optional voice interaction.

Provide wireframes and user interaction flows.

Explain how offline map tiles will be generated, stored and served locally.

Avoid frontend components that silently depend on external mapping services during offline operation.

## 16. API design

Design REST API endpoints such as:

```text
GET  /health
GET  /regions
POST /regions
GET  /attractions
GET  /attractions/{id}
POST /search
POST /chat
POST /geocode
POST /routes
POST /route-matrix
POST /itineraries
POST /itineraries/optimize
POST /feedback
GET  /languages
GET  /system/status
```

For each endpoint, specify:

- Request schema.
- Response schema.
- Validation.
- Error codes.
- Authentication requirements.
- Performance considerations.

Evaluate streaming responses using Server-Sent Events.

Generate example API request and response structures.

## 17. Repository structure

Propose a clean, modular Python repository following separation-of-concerns principles.

Consider the following initial structure:

```text
local-ai-tourist-guide/
├── config/
├── data/
├── docs/
├── notebooks/
├── scripts/
├── src/
│   ├── api/
│   ├── core/
│   ├── models/
│   ├── database/
│   ├── ingestion/
│   ├── geospatial/
│   ├── llm/
│   ├── rag/
│   ├── routing/
│   ├── recommendation/
│   ├── optimization/
│   ├── multilingual/
│   └── monitoring/
├── frontend/
├── tests/
│   ├── unit/
│   ├── integration/
│   ├── evaluation/
│   └── end_to_end/
├── docker/
├── migrations/
├── pyproject.toml
├── docker-compose.yml
├── .env.example
├── .gitignore
└── README.md
```

Explain the responsibilities of every major module.

Define dependency boundaries, interface contracts and configuration management.

## 18. Deployment and infrastructure

Design three deployment scenarios:

### Scenario A: Personal development computer

- Single user.
- Local CPU or GPU inference.
- Minimal infrastructure.
- Streamlit frontend.

### Scenario B: Hotel or tourist information center

- Multiple concurrent users.
- Local network access.
- Dedicated inference server.
- Optional internet access for data updates.

### Scenario C: Commercial multi-tenant deployment

- Multiple tourism businesses.
- Independent regional configurations.
- Custom branding.
- Separate tenant data.
- Centralized monitoring.
- Scalable inference.

For each scenario, estimate:

- CPU requirements.
- RAM requirements.
- GPU and VRAM requirements.
- Disk storage.
- Concurrent user capacity.
- Network requirements.
- Operating costs.
- Expected inference latency.
- Infrastructure complexity.

Clearly distinguish measured results from engineering estimates.

Design Docker Compose services, persistent volumes, network boundaries, health checks and backup procedures.

## 19. Testing and evaluation

Develop a comprehensive testing strategy.

Include:

- Unit tests.
- Integration tests.
- End-to-end tests.
- Geographic accuracy tests.
- Routing accuracy tests.
- Multilingual retrieval tests.
- Multilingual generation tests.
- Tool-calling tests.
- Hallucination tests.
- Data quality tests.
- Optimization feasibility tests.
- Load tests.
- Offline-operation tests.
- Security tests.

Define evaluation metrics including:

- Precision@K.
- Recall@K.
- NDCG@K.
- Mean Reciprocal Rank.
- Geographic constraint violation rate.
- Factual accuracy.
- Citation correctness.
- Hallucination rate.
- Tool-calling success rate.
- Itinerary feasibility rate.
- Response latency.
- Tokens per second.
- CPU, RAM and GPU utilization.

Design a multilingual golden evaluation dataset.

Include equivalent sightseeing questions in Greek, English, German and French initially.

Define measurable acceptance criteria for each development milestone.

## 20. Security, privacy and licensing

Evaluate:

- Prompt injection.
- Malicious source documents.
- SQL injection.
- Tool misuse.
- API security.
- User location privacy.
- GDPR considerations.
- Tenant isolation.
- Dependency vulnerabilities.
- Container security.
- Logging of sensitive information.
- Model licensing.
- OpenStreetMap ODbL obligations.
- Wikipedia and Wikivoyage licensing.
- Map tile licensing.
- Commercial redistribution restrictions.

The application must not transmit user queries, precise locations or preferences to external services when operating in offline mode.

Document all external network dependencies and provide a method for verifying offline operation.

## 21. Implementation roadmap

Divide implementation into independently testable phases.

Suggested phases:

- Phase 0: Environment and repository assessment.
- Phase 1: Local LLM and multilingual proof of concept.
- Phase 2: Geographic database and OpenStreetMap ingestion.
- Phase 3: Historical knowledge base and multilingual RAG.
- Phase 4: Tool-calling and geographic search.
- Phase 5: Offline routing and navigation.
- Phase 6: Recommendation and ranking engine.
- Phase 7: Itinerary optimization.
- Phase 8: Backend API.
- Phase 9: Frontend and interactive offline maps.
- Phase 10: Voice interaction.
- Phase 11: Testing, benchmarking and security.
- Phase 12: Production deployment.
- Phase 13: Multi-tenant commercial architecture.

For every phase, provide:

1. Objectives.
2. Dependencies.
3. Technical tasks.
4. Proposed files and modules.
5. Required packages.
6. Expected outputs.
7. Testing requirements.
8. Acceptance criteria.
9. Potential risks.
10. Estimated development effort.
11. Priority.
12. Whether the phase is essential for the MVP.

Identify the critical path and tasks that can be developed independently.

Break complex tasks into small, actionable development tickets suitable for implementation by Codex in separate sessions.

## 22. Required deliverables

Create the following planning documents inside a `docs/` directory, unless the repository already has an established documentation structure:

```text
docs/
├── IMPLEMENTATION_PLAN.md
├── SYSTEM_ARCHITECTURE.md
├── TECH_STACK_EVALUATION.md
├── DATABASE_DESIGN.md
├── DATA_ENGINEERING_PLAN.md
├── MULTILINGUAL_RAG_DESIGN.md
├── ROUTING_ENGINE_DESIGN.md
├── RECOMMENDATION_ENGINE.md
├── ITINERARY_OPTIMIZATION.md
├── API_SPECIFICATION.md
├── FRONTEND_DESIGN.md
├── TESTING_AND_EVALUATION.md
├── DEPLOYMENT_GUIDE.md
├── SECURITY_AND_LICENSING.md
├── HARDWARE_REQUIREMENTS.md
├── RISK_REGISTER.md
├── DEVELOPMENT_BACKLOG.md
└── REFERENCES.md
```

Also create a root-level `AGENTS.md` containing development instructions for future Codex sessions, including:

- Project objectives.
- Architecture principles.
- Python coding standards.
- Type-hint requirements.
- Documentation standards.
- Testing requirements.
- Security constraints.
- Dependency management.
- Database migration policy.
- Instructions for maintaining project documentation.
- Rules preventing fabricated geographic information.
- Rules for incremental implementation.

Preserve existing repository instructions and merge additions without overwriting established conventions.

## 23. Implementation principles

Follow these engineering principles:

- Prefer the simplest architecture that satisfies the requirements.
- Build the MVP before introducing advanced infrastructure.
- Use deterministic algorithms for geographic calculations.
- Use the LLM primarily for language understanding, tool orchestration and response generation.
- Never fine-tune a model unless evaluation demonstrates a clear need.
- Avoid vendor lock-in.
- Prefer open-source, commercially compatible software.
- Maintain data provenance.
- Ensure reproducibility.
- Use typed Python interfaces.
- Make components independently testable.
- Avoid hardcoded geographical locations.
- Design for offline-first operation.
- Document architectural trade-offs.
- Do not invent benchmark results or software capabilities.

## 24. Execution instructions

Begin by inspecting the repository in read-only mode.

Then:

1. Summarize the existing environment.
2. Identify missing information and document reasonable assumptions.
3. Evaluate the proposed technology stack.
4. Recommend the final MVP architecture.
5. Recommend the future production architecture.
6. Generate the implementation roadmap.
7. Create the required Markdown planning documents.
8. Create the development backlog with unique task identifiers and dependencies.
9. Identify the first five development tasks that should be implemented.
10. Provide a final summary of architectural decisions, unresolved questions and major project risks.

Do not install packages, download large models, start containers, modify system settings or implement application code during this planning stage.

Do not delete or overwrite existing project files without authorization.

After completing the planning documents, stop and wait for approval before beginning application implementation.