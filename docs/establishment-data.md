# Establishments and authorized review analytics

## Catalog design

The guide has one authoritative POI catalog. Its existing `places.id` remains the canonical identity for beaches, hospitality businesses, and other visitor locations. SQLite migration 14 adds beach profiles, linked beach sections and evidence. Migration 15 adds establishment profiles, evidence, external IDs, relationships and optional review aggregates. Existing names, aliases, opening hours, menus, dated prices, notices and routing access points remain in their current tables. There is no vector index or RAG pipeline. Valhalla's road graph stays separate from the catalog.

The fine-grained commercial taxonomy is a hierarchy of reusable codes. A venue keeps its original primary category and can carry several sourced subtype assignments. For example, the same Costa Kali record can be a beach bar, cocktail bar and beachfront restaurant, and be the venue for a Kallifteri beach section. Winery records can retain the existing attraction category. Identical external IDs cannot be assigned to different places. The seed retains existing IDs, so the old-to-current mapping is identity for pre-existing places.

In an establishment profile, a fact carries its source ID, check date, confidence and optional expiry. A Boolean `false` needs evidence. Missing, stale, and unresolved conflicting observations cannot satisfy a filter. The guide supports typed and selectable establishment, cuisine and dietary preferences. A dietary option never establishes allergen-safe preparation. Hours use the existing seasonal date ranges, weekdays and dated notices. The snapshot contains a small sourced commercial inventory and records derived from the previous beach work. It is not a verified census of the peninsula. Preserve the seed's unverified location labels.

## Discovery and review

Run candidate discovery separately from the local assistant. Downloads use the public Overpass endpoint, an on-disk cache, retry backoff and request spacing. The same script can report settlement objects and commercial candidates across the selected administrative areas and the configured 60 km search boundary.

```bash
.venv/bin/python scripts/discover_beach_facilities.py --mode establishments > /tmp/pelion-establishment-candidates.json
.venv/bin/python scripts/discover_beach_facilities.py --mode beaches > /tmp/pelion-beach-candidates.json
```

Add `--offline` to reuse a matching cached query or `--changed-since YYYY-MM-DD` for a changed-object scan. An incremental result omits unchanged features and is not a deletion feed. Narrow an overloaded query with `--bbox S W N E` or `--municipality REGEX`. Candidate matches use normalized Greek and Latin names, location, and known external IDs. Inspect candidates and their address, website or phone before assigning a new canonical ID. A similar name or a beach's proximity is evidence for manual follow-up, not a confirmed relationship. [Overpass public usage guidance](https://dev.overpass-api.de/overpass-doc/en/preface/commons.html) · [OSM attribution and licence](https://www.openstreetmap.org/copyright)

Use the settlement results to maintain a coverage checklist. The initial source pass added venues in Portaria, Milies, Chorefto, Tsagarada and the Argalasti area, and reused records from Platanias, Milina, Afissos and Agioi Saranta. Review remaining northern, central, western and southern settlements, including the mountain villages and small coastal settlements, as query results become available. Local businesses, municipal guides and public map records can support individual identity and facility observations. Commercial directories supply leads. An OSM restaurant, café, bakery or dietary tag remains a candidate pending verification. [Restaurant tagging](https://wiki.openstreetmap.org/wiki/Tag:amenity%3Drestaurant) · [Diet tagging](https://wiki.openstreetmap.org/wiki/Key:diet:vegan)

For beaches, the accepted facility labels are full-service, equipped, beach club, and resort beach. A beach can have more than one label. Under the default rules an equipped beach has documented beach equipment. Full service also requires toilets, showers, food, drinks and at least one configured extra. A club requires a confirmed beach association, seating, food or drinks, and a qualifying service such as music, cocktails or reservations. A resort section requires evidence of operator-managed facilities. Facility access is recorded separately from shoreline access. Source observations and provisional labels do not imply that facilities are open on the visit date. Government tender notices and award listings can help locate evidence, but an auction notice alone does not establish an operating facility. [Classification rules](../config/settings.yaml) · [MyCoast public service](https://www.gov.gr/en/upourgeia/upourgeio-oikonomikon/oikonomikon/MyCoast_app)

## Provider registry and permissions

The application registry applies deny-by-default permissions. It distinguishes identifier storage, rating and review retention, cache TTL, translation, summarization, sentiment, embeddings, retrieval, redistribution and attribution. These are local enforcement settings, not a statement that every account has the same rights. Review the signed agreement for the intended billing region, plan and application before enabling a new capability.

| Provider | Integration in this project | Policy reference |
| --- | --- | --- |
| OpenStreetMap | Public candidate discovery and durable OSM identifiers with attribution. A seven-day default local cache avoids repeating the same query. There are no review capabilities. | [ODbL and attribution](https://www.openstreetmap.org/copyright) |
| Google Places | Place ID and source-link support only. No API billing, live enrichment, rating ingestion, review ingestion, caching or analysis is enabled. | [Places API policies](https://developers.google.com/maps/documentation/places/web-service/policies) · [EEA terms](https://cloud.google.com/terms/maps-platform/eea) |
| Tripadvisor | Registry entry only. Commercial access, retention, caching and analysis are disabled. | [API master terms](https://tripadvisor-content-api.readme.io/reference/api-master-terms-new) |
| Foursquare | Registry entry only. Open-source POI data and commercial Places content need separate review before use. | [Open-source places](https://docs.foursquare.com/data-products/docs/access-fsq-os-places) |
| Yelp | Registry entry only. Commercial access, coverage, retention and processing are unconfirmed for this project. | [Developer FAQ](https://docs.developer.yelp.com/docs/places-faq) |
| Manual verification | Sourced business facts and identifiers. Never use public review text as primary evidence. | [Catalog refresh](data-refresh.md) |
| First-party feedback | Local file adapter. Explicit consent per row is required for analysis and aggregate display. Raw text is excluded from SQLite and from model prompts. | Local operator consent record and retention policy |

No commercial adapter is activated. Review-site ratings (Google, Tripadvisor, Restaurant Guru), each with its source link and check date, and review-derived menu fields are kept in the seed records and included in snapshots by the owner's decision (2026-12-06). Pass `--omit-ratings` to `scripts/build_catalog.py` to build a snapshot without them. The old Google rating script has been removed: type a Google Maps rating in by hand with the date it was read. No restricted content is embedded, cached, or included in new exports.

## First-party review workflow

An authorized operator supplies a private UTF-8 JSON Lines export. Each row has an opaque `id`, canonical `place_id`, `provider: "first_party"`, `consent_for_sentiment: true`, `consent_for_aggregate_display: true`, `text`, `published_at` and `expires_at` in YYYY-MM-DD format. `original_language` and a 1–5 `rating` are optional. Keep the consent record separately. Exclude names, emails, profile links and other reviewer identifiers from this export.

```bash
.venv/bin/python scripts/analyze_first_party_reviews.py /path/to/private-reviews.jsonl /tmp/pelion-approved-aggregates.json
.venv/bin/python scripts/build_catalog.py data/seed/places.yaml --allow-unverified \
  --review-insights /tmp/pelion-approved-aggregates.json --out data/catalog-establishments-review.sqlite
```

The analyzer checks provider permissions before reading input, excludes unconsented, expired and duplicate records, and keeps only aggregate counts. It uses a small ten-language lexicon, classifies unmatched text as unscored, and counts food quality, service, value and ambience. Per-venue and per-aspect summaries require at least three observations. Recency, sample size and a Wilson interval describe the observed sample. The interval does not correct selection bias, irony, limited language coverage or the representativeness of the reviews. No free-text excerpts, translations, summaries, author profiles, or embeddings are exported.

After a withdrawal or retention expiry, remove the source row from the private export, regenerate the aggregates and republish the authorized snapshot. Rebuild any retained aggregate copies that must reflect the deletion. The guide stops showing a cohort at its earliest expiry, even if an old snapshot remains on disk. A three-review input threshold is an exposure limit, not a guarantee of anonymity.

## Stage, validate and roll back

1. Build with an explicit `--out` path. Retain the original catalog in place. If promotion is separately authorized, preserve any approved backup before swapping.
2. Compare place IDs, source IDs, beach sections, relationships and foreign keys. Duplicate external source IDs fail validation; unresolved candidates remain outside the import.
3. For a local preview, point `catalog.path` in a copied settings YAML at the staged file and start the guide with `PLATANIA_GUIDE_CONFIG`. Select a port distinct from any running app.
4. Keep earlier snapshots untouched until verification and promotion are authorized. Restart the app after switching settings. Use the original configuration for rollback.

No live or production catalog was changed during this development pass.
