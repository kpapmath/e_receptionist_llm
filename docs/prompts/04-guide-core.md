# 4 · Guide core

```text
Implement platania_guide/guide.py: Guide.chat(ChatRequest) → ChatResponse.

FLOW
1. Clean input (length limits), pick the language (request, detected, or default), extract.
2. Resolve places by stable id: exact alias match on folded text first, then the extracted
   destination/origin. Use context.last_place_id for short follow-ups ("by car", "for 4 people").
3. Scope: refuse unrelated requests briefly (answer the local part of mixed requests); places
   outside 60 km of Platania → out_of_area (airports excepted). Campsite itself is not recommended.
4. Dispatch by intent:
   - recommend(category): eligible places, filtered by follow-up prefs (stage 5), sorted by route
     distance from the origin (straight-line when no route, labelled "straight-line"), paged in
     groups of 3 with "more" and "expand search" options. Each line: name (Greek alt name), distance,
     short description, facts (open today, establishments, rating). Beaches without a listed
     establishment get "confirm current road conditions before heading there".
   - details(place): header with category and distance, description, facts, beach journeys
     (every stored way of getting there), rating text with source, menu lines, sources, photos.
   - directions(place, mode): Valhalla route from the origin with distance, time and localized
     steps (cut to the word limit), Google Maps link; dated closure notices block the route; no
     router → unavailable with coordinates and a map link. public_transport → catalog bus/ferry/
     sea-taxi connections for the requested day.
   - visit_cost: low/high per person from catalog prices (costs.py): individual items per person,
     shared items divided by party size; ask for party size when shared costs matter; label partial
     totals and list missing items. Example: meal €14–18 + drink €4–6 each + €6 shared parking for
     2 → about €21–27 per person.
   - outing: stage 7. greeting: welcome with topic chips. unclear: clarify question.
5. Reply: text from i18n templates, sources (title, url, checked_on), map links, notes, follow-ups,
   context to echo back, a response id; speech text = plain version of the reply.
6. Ratings: show the first stored rating ("4.4/5 from 119 reviews, Restaurant Guru, checked
   2026-12-06"); "best rated first" sorts by it.
7. Logging (monitor.py): one line per step with timings; no raw messages unless enabled.

PERFORMANCE
- Python processing should take under ~10 ms per question (excluding the model and router).
  Cache route results (LRU, keyed by origin, place, mode); back off from a failing router for a
  short period and fall back to straight-line distances.

ACCEPTANCE
- Tests for each intent, out-of-area, mixed requests, closures, partial costs, paging, follow-up
  context, Greek and English replies; all with the fake router and rules extractor.
```
