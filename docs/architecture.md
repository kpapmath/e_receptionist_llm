# Architecture

The browser, desktop kiosk, and local API share the same Python application. `main.py` starts FastAPI on loopback, normally port 8000. `desktop.py` starts its own loopback server and embeds the UI in a Qt webview. Outside pages (maps, photos, sources) open in one reusable pop-up window with a **✕ Close** button; all windows share one browser profile. The desktop app reports the app ID `camping-louisa-guide`, so the taskbar shows the launcher's icon. Qwen3 and Valhalla run separately on local ports 8080 and 8002 by default.

```text
Browser or desktop kiosk
  ├─ Typed text or confirmed transcript → POST /chat
  └─ Recorded audio → POST /transcribe → ffmpeg + whisper.cpp → editable text

POST /chat
  → Qwen3 extracts request fields through llama-server
      └─ Built-in keyword extraction when configured or on model failure
  → Python validates the request and resolves places
  → Handler reads SQLite, calls local Valhalla when needed, or calculates costs
  → Localized reply with sources, map links, follow-ups, and a response ID
      └─ Optional POST /speak reads cached reply text through say or eSpeak NG
```

## Request and reply

1. **Extraction.** [llm.py](../platania_guide/llm.py) requests strict JSON for [`ExtractedRequest`](../platania_guide/schemas.py). Qwen3 receives the message as data with thinking disabled. It extracts language, intent, places or category, travel mode, date, party size, and cost items. It has no catalog, router, or network tools. The keyword fallback handles extraction failures and can double-check an unrelated classification.
2. **Scope and resolution.** [guide.py](../platania_guide/guide.py) resolves stable place IDs using accent-folded names and transliterated aliases. The 60 km WGS84 geodesic boundary stays centred on Platania. Ordinary directions default to Camping Louisa and allow a different origin. Airport hubs are a specific eligibility exception. Confirmed closures can block routes even when the map graph still connects them.
3. **Handlers.** Python filters and ranks eligible catalog records, computes costs from valid prices, uses Valhalla for road or walking routes, and reads bus and boat schedules from dated catalog connections. Missing data can produce a clarification, partial estimate, or an unavailable result. A recommendation may show a labelled straight-line distance when road distance is unavailable.
4. **Reply.** Templates in [i18n.py](../platania_guide/i18n.py) and [locales](../platania_guide/locales/) render replies in the selected or detected language. The response carries place IDs, sources, notes, route or cost data, map links, and follow-up groups. [personalize.py](../platania_guide/personalize.py) allowlists preference values. The client can widen eligible searches, page through results, and open the exact catalog record for more detail.
5. **Session UI.** The start screen supplies topic tiles, a short wizard, and a waving avatar with a reduced-motion fallback. The full-width on-screen keyboard opens on input click or tap. In-app Previous steps through wizard questions and answers, with the topics page as its boundary. The optional kiosk idle reset clears conversation state and guest choices.

## Day-trip planner

- All day-trip plans depart from and return to Camping Louisa. Guests choose interests, date, walking or driving, 2–10 hours, and one to four requested stops.
- Driving limits are **up to 5, 10, 15, 20, 30, 40, 50, or 60 km**, or a band of **5–15, 15–30, or 30–60 km** from camp to each candidate (straight-line distance to the stop's route point), or any distance within the guide area. Walking skips the driving question and starts with a 2 km route limit. The first leg can use the trip limit or an additional maximum of **1, 2, 5, 10, 15, 20, 30, or 45 km** in the selected mode. Both applicable limits must pass.
- The planner filters candidates by category, eligibility, access restrictions, available hours data, and transport mode. It checks route distances, travel time between stops, approximate visit time, and the return leg against the budget. The result shows kilometres and estimated time for each leg. It can return fewer stops when a full plan does not fit.
- Suggestions vary among nearby eligible candidates. **Try another plan** retains the choices, and the nearest-first pass can recover a plan with more stops. A repeated itinerary is possible. Island ideas appear separately with directions to boat information. A timed mainland plan requires a usable local router.

## Catalog and beach classifications

SQLite schema **15** is defined by the numbered migrations in [catalog/migrations](../platania_guide/catalog/migrations/). The snapshot stores places, aliases, sources, hours, prices, notices, photos, rentals, trail details, ratings, menus, dated events, and transport connections. The importer validates a staged snapshot, preserves the previous file for rollback, and publishes the new one. Restart the app after publishing.

A beach can be marked **With establishments** by a sourced record for a shoreline taverna, restaurant, cantina, or beach bar. The loader also links reviewed restaurants within **300 m straight-line from the mapped beach point**. A beach is **Organised** when dated facility evidence confirms umbrellas, sunbeds or a beach club or hotel section, or when it has a recorded canteen or beach bar. **Quiet** beaches have neither. Beach replies without a listed establishment advise guests to confirm current road conditions. See [catalog refresh](data-refresh.md) for evidence and review fields.

Ratings from review sites are stored per place with their source, review count, link and check date. The first one is shown and used for "best rated first".

## Follow-up distance choices

Every list answer that has a distance question offers the same choices: **up to 1, 2, 5, 10, 15, or 30 km**, the bands **1–5, 5–15, 15–30 km**, **over 30 km**, or anywhere. A band keeps places at least the lower and at most the upper distance from the guest's origin (road distance when the router has it, otherwise straight-line). The question appears for restaurants, cafés, bars, beaches, trails, activities, villages, sights, rentals, medical help and ATMs.

## Establishment data and reviews

Specialized establishment records reuse catalog place IDs and dated source evidence. Beach relationships and fine-grained venue classifications are independent of primary POI categories. Structured cuisine or dietary filters require supporting facts. The assistant works offline with the staged catalog. Optional discovery runs separately against OpenStreetMap, and permitted first-party review summaries are imported as expiring aggregates. [Establishment data and provider policy](establishment-data.md)

## Local endpoints and interfaces

| Endpoint | Role |
| --- | --- |
| `GET /`, `GET /static/…`, `GET /photos/…` | Browser and desktop UI, bundled assets, and catalog photos |
| `GET /health`, `GET /api/config`, `GET /api/start` | Component status, UI settings, and localized topic questions |
| `POST /chat` | Typed questions or confirmed transcripts, with validated context and follow-up payloads |
| `POST /transcribe`, `POST /speak` | Local transcription and optional synthesis of cached replies |
| `/api/admin/login`, `/api/admin/settings`, `/api/admin/logs` | Operator sign-in, display settings, and logs |

The principal interfaces are `Catalog` with `SqliteCatalog`, `IntentExtractor` with llama.cpp and keyword implementations, `Router` with Valhalla and a disabled implementation, and local speech adapters. See [app.py](../platania_guide/app.py) for dependency wiring.

## Privacy and external links

The shipped launchers bind to loopback. Logs record request shape, decisions, and timings. Raw guest-message logging is off by default, and synthesis uses a short-lived reply cache. The transcription adapter deletes its temporary audio files. Map and image-search URLs are built locally. Opening one sends the URL to the external provider through the guest's browser or the desktop webview. Research, downloads, and optional catalog enrichment happen outside the offline request path.

Record model and data licences in the [release checklist](release-checklist.md), including OpenStreetMap attribution and the terms for any redistributed menus, ratings, documents, or photos.
