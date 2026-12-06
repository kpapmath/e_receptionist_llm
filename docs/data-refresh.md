# Catalog research, review and refresh

The guide serves a local SQLite snapshot offline. Research and refresh happen online, with source records stored in a YAML file. `scripts/build_catalog.py` validates and publishes the snapshot and keeps the previous file for rollback. The current schema is version 15. [Architecture](architecture.md#catalog-and-beach-classifications)

## Before the first reviewed snapshot

1. **Centre point.** Confirm the Platania village point (39.14102, 23.27441) against the OSM import. Then set `region.center.verified: true` in `config/settings.yaml`.
2. **Campsite entrance.** The configured Camping Louisa point is marked verified. Confirm it still matches the guest entrance and keep the `camping-louisa` catalog record in sync if it moves.
3. **Review the seed.** Copy `data/seed/places.yaml` to a dated working YAML and verify the records intended for guests. Prioritize entrance points, access and seasonality, practical services, transport, and prices that will be used in answers. Amend or remove records you cannot support.

## Sources

| Source | Extract |
| --- | --- |
| Camping Louisa | Name, guest entrance, campsite-approved details |
| [South Pelion municipality](https://dnpiliou.gov.gr/category/anakoinoseis/), [Volos](https://dimosvolos.gr/el), [Zagora–Mouresi](https://www.dimos-zagoras-mouresiou.gr/) | Attractions, beaches, facilities, parking, closures (as `notices`), dated events |
| Businesses' own sites, e.g. [Aramis (Platania)](https://archontikoseasidehotel.gr/aramis-food-drinks/), [En Plo (Milina)](https://enplomilina.com/) | Location, hours, seasonal closures, accessibility, menu prices with their units |
| [Geofabrik Greece extract](https://download.geofabrik.de/europe/greece/index.html) / OpenStreetMap | Coordinates, entrances and parking areas, road geometry (ODbL attribution) |

Example searches: `site:dnpiliou.gov.gr Πλατανιάς κλειστός δρόμος`, `Μηλίνα ταβέρνα μενού τιμές`, `Platania Pelion beach parking`. Use directories only to find leads. Take facts from the publisher's own page or PDF.

## Recording facts

Record the source and check date for each fact. The example uses abbreviated coordinates and illustrative IDs.

```yaml
sources:
  - id: enplo-menu-2026
    url: https://enplomilina.com/menu        # exact page or PDF
    title: En Plo menu (summer 2026)
    kind: business
    checked_on: 2026-06-01
    published_on: 2026-05-15                 # if stated

places:
  - id: en-plo-milina                        # stable, never reused
    category: restaurant
    name_el: Εν Πλω
    name_en: En Plo
    aliases: [En Plo Milina, Εν Πλω Μηλίνα]
    lat: 39.16...
    lon: 23.21...
    access_lat: ...                          # entrance or parking where routes should end
    access_lon: ...
    access_kind: parking
    review_status: reviewed
    checked_on: 2026-06-01
    source_id: enplo-menu-2026
    hours:
      - {season_start: "05-01", season_end: "10-15", opens: "12:00", closes: "23:30",
         source_id: enplo-menu-2026, checked_on: 2026-06-01}
    prices:
      - {kind: food, item_en: Main course, item_el: Κυρίως πιάτο, low_eur: 12, high_eur: 22,
         unit: per_person, valid_from: 2026-05-01, valid_to: 2026-10-15,
         source_id: enplo-menu-2026, checked_on: 2026-06-01}
      - {kind: parking, item_en: Parking, item_el: Στάθμευση, low_eur: 0, high_eur: 0,
         unit: per_vehicle, source_id: ..., checked_on: ...}

notices:
  - id: platania-road-2026-07
    place_id: platania-beach
    kind: closure
    modes: [driving]
    title_en: Coastal road closed for works
    title_el: Κλειστός παραλιακός δρόμος λόγω έργων
    valid_from: 2026-07-01
    valid_to: 2026-07-20
    source_id: dnpiliou-notice-1234
    checked_on: 2026-06-30
```

Price units: `per_person` and `per_item` are charged to each person. `per_vehicle`, `per_group` and `per_set` are shared; `per_set` uses `people_per_unit`, so two sunbeds plus an umbrella is 2. Mark sample, undated or out-of-season prices: `is_sample: true` keeps a price out of estimates, and `valid_to` makes it expire.

If a menu is scanned, use OCR, then check every number and unit against the original. If sources conflict, prefer a dated municipal notice for access and closures, and the business's own current page for venue details. If a conflict can't be resolved, leave the field out; the guide will report it as unknown.

## Ratings and reviews

Restaurants, cafés and bars carry review-site ratings in `ratings:`, each with its source, value, review count, page URL and check date. The guide shows the first entry and uses it for "best rated first". The snapshot builder includes them by default; `--omit-ratings` builds without them.

```yaml
    ratings: [{"source": "Tripadvisor", "value": 4.4, "count": 84, "url": "https://www.tripadvisor.com/...", "checked_on": "2026-12-06"}]
```

- Read each figure on the rating page itself and record the date. When two sites disagree, list both; the first is shown.
- Type Google Maps ratings in by hand (`google_rating`, `google_reviews`, `google_checked_on`). Automated collection from Google Maps is not allowed by Google's terms.
- Sentiment summaries from your own guests' reviews need explicit consent and go through the first-party workflow. [Establishment and review workflow](establishment-data.md#first-party-review-workflow)

## Beach establishments

- Record verified shoreline tavernas, restaurants, cantinas, and beach bars on the beach record with `food_nearby: [restaurant, canteen, beach_bar]`, listing only the types supported by the evidence. Set `food_source_id` to a dated entry in `sources`.
- Use Google Maps to locate or cross-check a venue when a listing is accessible. Confirm that it serves the same beach or shoreline. Prefer the venue's own page, a municipal record, or corroborating local guidance for the stored source. Keep access, hours, and seasonal service as separate facts.
- The runtime also associates reviewed restaurant records within 300 m straight-line of the mapped beach point. Check beach and restaurant coordinates before relying on that association. A beach without a listed establishment gets a notice to confirm current road conditions.
- **Organised beaches.** In "What kind of beach?" a beach counts as organised when dated facility evidence in its `beach_profile` confirms umbrellas, sunbeds or a beach club or hotel section, or when `food_nearby` lists a `canteen` or `beach_bar`. "Quiet" leaves out both organised beaches and beaches with establishments.

## Photos

Add `photos:` to a place and put the image in `data/photos/`. Replies show the first listed photo whose file exists, with its credit and licence. [Photo format and licence rules](../data/photos/README.md)

Two scripts find openly licensed photos (CC0, public domain, CC BY, CC BY-SA) for places that have none. Both make a dry run by default; `--write` downloads the image and adds `photos:` to the YAML. Look at every photo before release, then rebuild the catalog.

```bash
.venv/bin/python scripts/commons_photos.py --only milina          # Wikimedia Commons, geotagged near the place
.venv/bin/python scripts/openverse_photos.py --skip mourtias-beach --write   # Openverse (Flickr, Wikimedia and others)
```

In the desktop app, "📷 Photos" links open Google Images in a pop-up that shows the first HD photo (at least 1280 × 720) over the whole window; **▦ More photos** shows all results.

## Buses and boats (`connections:`)

Bus, ferry and sea-taxi links between two catalog places go under `connections:` in the catalog YAML. The guide uses them for "by bus" or "by boat" questions, for island directions, and for "what buses are there?". It suggests at most one change, on the mainland.

- **KTEL buses:** copy times from the official KTEL Magnesia timetable PDF ([ktelvolou.gr](https://www.ktelvolou.gr/el/routes/), call centre 24210 33254). Each `timetables` entry has `valid_from`/`valid_to` dates, `weekdays` (Monday = 0), `outbound` (departures from `from_id`) and `inbound` (departures back). The winter 2026–27 timetable runs to 2027-06-21. Add the summer timetable when KTEL publishes it, usually in late June; until then the guide says it has no timetable for those dates.
- **Ferries and sea taxis:** without a fixed timetable, put frequency, season and booking in `summary_en`/`summary_el`, and typical crossing times in `duration_min`/`duration_max`.

## Distances

Lists and place details can show cached Valhalla driving distances from the selected origin. When that route distance is unavailable, they can show the labelled geodesic distance from the Platania centre. Island distances are labelled separately. The day planner requires routed distance and time for each leg, including the return to camp. The 60 km eligibility boundary always uses geodesic distance from the Platania centre, with an exception for airport hubs.

## Rentals, activities, trails and events

- **Rentals** (`category: rental`): set `rental_kinds` to one or more of car, scooter, motorbike, bicycle, ebike, boat. Replies list what each office rents.
- **Activities** (`category: activity`): kayaking, diving, horse riding, adventure parks, guided tours.
- **Trails** (`category: trail`): use the trailhead coordinates with `access_kind: trailhead`. Record published distance, duration, ascent, difficulty, endpoint or turning point, and map URL where supported. Confirm access and trail conditions before review.
- **Events** (`events:`): `kind` is festival, sport or culture, `place_id` is where it happens (directions go there), and `start`/`end` give the dates. Church feasts fall on the same date every year (`annual: true`). Races repeat yearly on dates announced later: keep the last known date with `date_confirmed: false`, and the guide says the new date is not announced yet. For festivals known only roughly, `when_en`/`when_el` replaces the date ("Early August"). The festival list comes from the South Pelion municipality's summer announcement, usually published in June; refresh it each year.

## Publish, refresh, roll back

```bash
.venv/bin/python scripts/build_catalog.py data/catalog/places-2026-06-01.yaml   # rejects unverified records
.venv/bin/python scripts/build_catalog.py --rollback                            # restore previous snapshot
```

The importer checks source references, duplicate IDs, SQLite integrity and foreign keys. It reports places outside the radius and reads the staged file with the runtime reader before publishing. The guide applies eligibility at request time, including the airport exception. Restart the app to load the new snapshot, and keep the matching app revision if a rollback crosses a schema version.

Review intervals are set in `catalog.stale_after_days`: prices 365 days, hours 180, place records 730. The guide labels stale fields and won't use stale prices in estimates. Notices expire by their `valid_to` date.

Refresh each data set on its own schedule:

| Data | How |
| --- | --- |
| Places, hours, prices, notices | Edit YAML, then `build_catalog.py` |
| Routing graph | `scripts/valhalla.sh build` writes the graph build date to `data/valhalla/EXTRACT_DATE`. Keep a copy of the previous tiles directory for rollback |
| Models | Change `scripts/versions.env`, run `download_models.sh`, then re-run `eval_extractor.py` and `check_components.py` |
