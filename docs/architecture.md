# Architecture

```mermaid
flowchart LR
    Visitor[Camping Louisa guest] --> Browser[Local browser]
    Browser -->|typed or edited transcript| API[FastAPI /chat]
    Browser -->|16 kHz WAV| STT[/transcribe: whisper.cpp/]
    STT --> Browser
    API --> Intent[llama-server: ExtractedRequest JSON]
    Intent -. invalid or down .-> Rules[Keyword extractor]
    Intent --> Scope[guide.py: scope, language, radius, name resolution]
    Rules --> Scope
    Scope -->|allowed| Handlers[recommend / details / directions / cost / outing]
    Scope -->|unrelated or unclear| Templates[i18n templates]
    Handlers --> Catalog[(SQLite snapshot, read-only)]
    Handlers --> Router[Valhalla :8002]
    Handlers --> Templates
    Templates --> Browser
    Browser -->|response id| TTS[/speak: say or eSpeak NG/]
```

## Request path

1. **Extraction** (`llm.py`). The visitor text goes to `llama-server` wrapped as data. The model must return the `ExtractedRequest` JSON schema (enforced by `response_format`), with thinking turned off. Pydantic validates the result. If parsing fails or the server is down, the keyword extractor is used instead. The model has no tools, database access or network.
2. **Language.** A language picked in the UI wins. Otherwise Greek script means `el`, and anything else uses the model's guess. Unreleased languages fall back to the default and add a note.
3. **Scope** (`guide.py`). An unrelated request gets the localized refusal. A mixed request gets its sightseeing part answered and a decline line added. Follow-up messages ("by car", "we are 3") continue the pending question through the `context` that the browser echoes back.
4. **Resolution.** Names become canonical place IDs through accent-folded, transliterated alias keys (`text.search_key`). The most specific match wins. A tie triggers a "which one?" question. Every destination passes the geodesic radius check, including ones that come from the model's output or from the browser context.
5. **Handlers.** These filter out closed or ineligible places *before* ranking, and route from the configured campsite entrance unless the visitor gives another origin. Routes end at the place's entrance, parking area or trailhead. An active closure notice blocks routing for its dates. Cost estimates use only real, current, non-stale prices.
6. **Reply.** The text comes from `i18n.py` templates filled with validated values. A short spoken version is cached under a random response ID, and `/speak` will only synthesize text from that cache.

## Interfaces

| Interface | Implementations | Swap point |
| --- | --- | --- |
| `Catalog` (`catalog/repository.py`) | `SqliteCatalog` | PostgreSQL/PostGIS later |
| `IntentExtractor` (`llm.py`) | `LlamaServerExtractor`, `RuleBasedExtractor`, `FallbackExtractor` | `llm.backend` |
| `Router` (`routing.py`) | `ValhallaRouter`, `NullRouter` | `routing.backend` |
| `SpeechToText` / `TextToSpeech` (`speech/`) | whisper.cpp; `say`, eSpeak NG | `speech.*.backend` |

## Catalog schema (v1)

`platania_guide/catalog/migrations/0001_init.sql`. The tables are `places`, `aliases` (with precomputed search keys), `opening_hours` (seasonal, by weekday), `prices` (unit, people per unit, shared flag, validity dates, sample flag), `notices` (closure/access/event with affected modes and validity dates) and `sources`. Every hours row, price and notice must reference a source and a `checked_on` date. Migrations are numbered SQL files applied via `PRAGMA user_version`. The app refuses to start on a schema version it doesn't expect.

## Privacy and logging

- The server only binds to loopback (`main.py` refuses anything else).
- Logs record intent, reply kind, language and latency. They never include message text, transcripts or coordinates (covered by a test).
- Uploaded audio lives in a temporary directory that is deleted after transcription.

## Licences to record before release

OpenStreetMap data (ODbL, attribution required), Qwen3 weights (Apache 2.0), whisper.cpp and ggml models (MIT), llama.cpp (MIT), Valhalla (MIT), eSpeak NG (GPL-3.0, invoked as a separate program). Check reuse terms for each business menu or municipal document before adding it as a source.
