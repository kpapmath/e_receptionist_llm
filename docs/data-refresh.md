# Catalog research, review and refresh

The guide serves a reviewed SQLite snapshot offline. Research and refresh happen online, editing a YAML file. `scripts/build_catalog.py` then validates it, publishes it and keeps the previous snapshot for rollback.

## Before the first reviewed snapshot

1. **Centre point.** Confirm the Platania village point (39.14102, 23.27441) against the OSM import. Then set `region.center.verified: true` in `config/settings.yaml`.
2. **Campsite entrance.** Verify the Camping Louisa guest entrance with the campsite, set `origin.default.lat/lon`, and set `verified: true`. Update the `camping-louisa` record in the catalog to match.
3. **First places.** Research 25–40 places across beaches, attractions, villages, restaurants, cafés and bars. Copy `data/seed/places.yaml` to `data/catalog/places-YYYY-MM-DD.yaml` and replace the seed records.

## Sources

| Source | Extract |
| --- | --- |
| Camping Louisa | Name, guest entrance, campsite-approved details |
| [South Pelion municipality](https://dnpiliou.gov.gr/category/anakoinoseis/), [Volos](https://dimosvolos.gr/el), [Zagora–Mouresi](https://www.dimos-zagoras-mouresiou.gr/) | Attractions, beaches, facilities, parking, closures (as `notices`), dated events |
| Businesses' own sites, e.g. [Aramis (Platania)](https://archontikoseasidehotel.gr/aramis-food-drinks/), [En Plo (Milina)](https://enplomilina.com/) | Location, hours, seasonal closures, accessibility, menu prices with their units |
| [Geofabrik Greece extract](https://download.geofabrik.de/europe/greece/index.html) / OpenStreetMap | Coordinates, entrances and parking areas, road geometry (ODbL attribution) |

Example searches: `site:dnpiliou.gov.gr Πλατανιάς κλειστός δρόμος`, `Μηλίνα ταβέρνα μενού τιμές`, `Platania Pelion beach parking`. Use directories only to find leads. Take facts from the publisher's own page or PDF.

## Recording facts

Each fact carries its source and the date it was checked:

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

## Google ratings (restaurants, cafés, bars)

Recommendation lists for restaurants (including tavernas), cafés and bars are ordered by Google Maps rating, best first, with more reviews breaking ties. Places without a rating follow in distance order. "Nearest …" directions still use distance. Each rating is shown with its review count and the date it was read.

```bash
export GOOGLE_MAPS_API_KEY=...                # key with "Places API (New)" enabled
python scripts/google_ratings.py              # dry run: prints each match with its address
python scripts/google_ratings.py --write      # writes google_rating / google_reviews / google_checked_on
python scripts/build_catalog.py data/seed/places.yaml --allow-unverified
```

Check every printed match. The search only accepts results within `--max-km` (default 3 km) of the recorded position, which is still the village centre for unconfirmed venues. Refresh ratings each season, and check that storing them complies with the Google Maps Platform terms for your deployment.

## Photos

Add `photos:` to a place and put the image in `data/photos/`. That folder's `README.md` has the format and the licence rules. Replies show the first photo whose file exists, with its credit and licence. Places without one show no picture.

## Buses and boats (`connections:`)

Bus, ferry and sea-taxi links between two catalog places go under `connections:` in the catalog YAML. The guide uses them for "by bus" or "by boat" questions, for island directions, and for "what buses are there?". It suggests at most one change, on the mainland.

- **KTEL buses:** copy times from the official KTEL Magnesia timetable PDF ([ktelvolou.gr](https://www.ktelvolou.gr/el/routes/), call centre 24210 33254). Each `timetables` entry has `valid_from`/`valid_to` dates, `weekdays` (Monday = 0), `outbound` (departures from `from_id`) and `inbound` (departures back). The winter 2026–27 timetable runs to 2027-06-21. Add the summer timetable when KTEL publishes it, usually in late June; until then the guide says it has no timetable for those dates.
- **Ferries and sea taxis:** without a fixed timetable, put frequency, season and booking in `summary_en`/`summary_el`, and typical crossing times in `duration_min`/`duration_max`.

## Distances

Lists and place details show the driving distance from the guest's starting point, from Valhalla, cached in memory. Islands show the distance across the sea. If Valhalla is unavailable, replies show the straight-line distance from Platania, labelled as such, and retry routing after 60 seconds. The 60 km area check always uses straight-line distance.

## Rentals, activities, trails and events

- **Rentals** (`category: rental`): set `rental_kinds` to one or more of car, scooter, motorbike, bicycle, ebike, boat. Replies list what each office rents.
- **Activities** (`category: activity`): kayaking, diving, horse riding, adventure parks, guided tours.
- **Trails** (`category: trail`): `lat`/`lon` is the trailhead, with `access_kind: trailhead`. Add `trail_km`, `trail_minutes`, `trail_ascent_m` and `trail_difficulty` (easy, moderate or hard) as the trail source publishes them. Walk each trail before marking it reviewed: storms damage paths.
- **Events** (`events:`): `kind` is festival, sport or culture, `place_id` is where it happens (directions go there), and `start`/`end` give the dates. Church feasts fall on the same date every year (`annual: true`). Races repeat yearly on dates announced later: keep the last known date with `date_confirmed: false`, and the guide says the new date is not announced yet. For festivals known only roughly, `when_en`/`when_el` replaces the date ("Early August"). The festival list comes from the South Pelion municipality's summer announcement, usually published in June; refresh it each year.

## Publish, refresh, roll back

```bash
.venv/bin/python scripts/build_catalog.py data/catalog/places-2026-06-01.yaml   # rejects unverified records
.venv/bin/python scripts/build_catalog.py --rollback                            # restore previous snapshot
```

The importer checks source references, duplicate IDs, the radius (places outside it are reported and never recommended), SQLite integrity and foreign keys. It then opens the staged file with the runtime reader before swapping it in. Restart the app to load the new snapshot.

Review intervals are set in `catalog.stale_after_days`: prices 365 days, hours 180, place records 730. The guide labels stale fields and won't use stale prices in estimates. Notices expire by their `valid_to` date.

Refresh each data set on its own schedule:

| Data | How |
| --- | --- |
| Places, hours, prices, notices | Edit YAML, then `build_catalog.py` |
| Routing graph | `scripts/valhalla.sh build` (writes `data/valhalla/EXTRACT_DATE`). Keep a copy of the previous tiles directory for rollback |
| Models | Change `scripts/versions.env`, run `download_models.sh`, then re-run `eval_extractor.py` and `check_components.py` |
