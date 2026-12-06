# Prompts to recreate the project with an AI coding assistant

These files let an AI coding assistant (for example Claude Code) rebuild the Camping Louisa local guide from an empty folder, one stage at a time. Each stage is a self-contained prompt with goals, rules and acceptance checks.

## How to use them

1. Start a new session in an empty repository.
2. Paste [00-context.md](00-context.md) first. It holds the project brief, the fixed decisions and the rules every stage must follow.
3. Paste the stage prompts in order. Finish each stage, run its acceptance checks and commit before moving on.
4. When a stage depends on real-world data (coordinates, hours, prices, ratings), the assistant must cite sources and mark anything unchecked as `unverified`. It never invents facts.

Keep the prompts in step with the code: when a feature changes, update the stage prompt that describes it.

## Stages

| # | Prompt | Builds |
| --- | --- | --- |
| 0 | [Context](00-context.md) | Shared brief, constraints and conventions (always paste first) |
| 1 | [Foundation](01-foundation.md) | Repository layout, settings, FastAPI skeleton, test harness |
| 2 | [Catalog](02-catalog.md) | Pydantic models, SQLite migrations, YAML importer, repository, rollback |
| 3 | [Request extraction](03-extraction.md) | Qwen3 via llama.cpp, the extraction prompt, keyword fallback |
| 4 | [Guide core](04-guide-core.md) | Scope rules, place resolution, recommendations, details, directions, costs |
| 5 | [Follow-ups and filters](05-followups.md) | Clickable follow-up questions, distance bands, beach types, travel modes |
| 6 | [Routing, terrain and journeys](06-routing-terrain.md) | Valhalla, SRTM elevation, stored journeys, sea routes for boats |
| 7 | [Day-out planner](07-outing-planner.md) | Round trips from the camp with time and distance limits |
| 8 | [Languages](08-languages.md) | Ten-language reply templates and UI strings |
| 9 | [Web UI](09-web-ui.md) | Start screen, wizard, on-screen keyboard, avatar, idle reset, admin panel |
| 10 | [Desktop kiosk](10-desktop-kiosk.md) | pywebview shell, pop-up window, photo viewer, taskbar icon |
| 11 | [Speech](11-speech.md) | whisper.cpp transcription and optional speech output |
| 12 | [Catalog data research](12-data-research.md) | Sources, beaches, establishments, ratings, photos, transport |
| 13 | [Operations and release](13-operations.md) | Setup scripts, monitoring, docs, offline release checks |
| 14 | [Email results (future)](14-email-results.md) | Optional "email me this" feature |

The runtime prompt given to the local model is defined in [prompts.py](../../platania_guide/prompts.py) and documented in [the visitor policy](../platania_local_ai_guide_prompt.md). Stage 3 recreates it.
