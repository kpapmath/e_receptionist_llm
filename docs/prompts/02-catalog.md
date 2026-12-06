# 2 · Catalog

```text
Build the place catalog: YAML seed → validated pydantic models → SQLite snapshot → read-only repository.

MODELS (platania_guide/catalog/models.py)
- Source {id, title, url, kind municipality|business|map|campsite|other, checked_on}.
- Place {id (stable slug), category beach|attraction|village|trail|restaurant|cafe|bar|campsite|
  medical|atm|island|rental|activity|event|airport, name_el, name_en (+ other languages optional),
  aliases, lat, lon, optional access_lat/access_lon (the real entrance; route_point property),
  descriptions per language, source_ids, verified flag, checked_on, hours (OpeningHours with
  source and date), prices (Price kind food|drink|admission|parking|beach_equipment|transport|other,
  unit per_person|per_item|per_vehicle|per_set|per_group, low/high EUR, source, date), photos
  (file, credit, licence, source url), ratings (Rating source, value, scale, review_count, url,
  checked_on), menu items, rental kinds, trail difficulty/length/route, beach facility evidence,
  food_nearby (restaurant|canteen|beach_bar), google_rating fields, and phone with phone_source_id and
  phone_checked_on (a phone without both is rejected)}.
- Notice {place_id, kind closure|access|event, title per language, valid_from/valid_to, source}.
- Connection {mode bus|ferry|sea_taxi, from, to, operator, phone, timetable with dated validity, source}.
- Event {kind festival|sport|culture, dates, place, source}.
- PlaceRoute {origin_id, place_id, mode driving|motorbike|bicycle|walking|boat, distance_km,
  duration_min, ascent_m, descent_m, max_slope_pct, method valhalla|sea_route, computed_on}.
- CatalogFile {snapshot_date, sources, places, notices, connections, events, routes}.

STORAGE
- Numbered SQL migrations in catalog/migrations/0001_init.sql … ; PRAGMA user_version = latest.
  Foreign keys on. Index place category and folded names/aliases.
- importer.py: load_catalog_file(yaml) (also merges routes.yaml beside it), validate (unknown
  source ids, out-of-region places, duplicate ids, unverified records unless --allow-unverified,
  stale route place ids → warning), write_snapshot to a staged file, check it, then atomically
  replace data/catalog.sqlite keeping the previous file for rollback. Option to omit copied
  third-party ratings (include_ratings, default true).
- scripts/build_catalog.py <yaml> [--allow-unverified] [--omit-ratings] [--rollback].
- repository.py: Catalog protocol + SqliteCatalog (read-only, loads everything into memory at
  start: places by id, folded-name index, notices, connections, events, ratings, routes).
  find_by_name(text) returns alias matches; route(origin_id, place_id, mode) returns a PlaceRoute.
  Refuse to open a snapshot with an unsupported schema version, with a clear message.
- freshness.py: is_stale(checked_on, kind, today).

ACCEPTANCE
- Build the fixture catalog in tests; round-trip every model; rollback restores the previous file;
  a schema mismatch gives a clear error; unverified records are rejected without the flag.
```
