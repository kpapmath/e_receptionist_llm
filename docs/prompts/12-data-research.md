# 12 · Catalog data research

```text
Fill data/seed/places.yaml with real places around Platania (within 60 km), following
docs/data-refresh.md and docs/establishment-data.md. Research online, but record only what a
source states, with its URL and today's date as checked_on. Mark every record unverified until the
operator reviews it.

COVERAGE
- Beaches of South Pelion and the Pagasetic coast (Platania, Mikro, Ftelia, Kastri, Lepetous,
  Vromoneri, Vlachorema, Katigiorgis, Theotokos, Lyri, Mourtias, Paltsi, Melani, Potistika,
  Mortitsa, Komos, Potoki, Klossou, Agioi Saranta, Kala Nera, Chorefto, Mylopotamos, Papa Nero,
  Plaka, Agios Ioannis, Koropi, Olive Bay, Labinou …), villages (Promyri, Lafkos, Milina, Argalasti,
  Trikeri, Milies, Tsagarada, Portaria, Makrinitsa, Afissos, Volos …), sights, trails
  (kalderimia), islands (Skiathos, Skopelos, Alonissos), restaurants, cafés, bars, rentals,
  activities, events and festivals, medical services, ATMs, Volos and Skiathos airports.
- Coordinates from OpenStreetMap (node/way ids in comments); access points for entrances.
- Beaches: dated facility evidence (umbrellas, sunbeds, toilets, showers, lifeguard, parking,
  accessibility …) with method and confidence; food_nearby when a canteen, restaurant or beach bar
  is known; scripts/discover_beach_facilities.py proposes candidates from OSM for review.
- Ratings: per place {source (Google, Tripadvisor, Restaurant Guru …), value, scale, review_count,
  url, checked_on}. Respect each provider's terms; aggregator ratings are labelled with their site.
  First-party guest reviews: scripts/analyze_first_party_reviews.py imports consented exports as
  expiring aggregates.
- Photos: freely licensed only (Wikimedia Commons via scripts/commons_photos.py, Openverse via
  scripts/openverse_photos.py), with author, licence and source URL in data/photos/README.md.
- Contact phones for restaurants, cafés, bars and rentals, only from the venue's own site or a listing
  whose address and map point match (check the coordinates: other villages share names), with source and date.
- Transport: KTEL bus and ferry/sea-taxi connections with dated timetables, operator phones and sources.
- Hours and prices only from municipal or business sources, with dates; never estimated.

ACCEPTANCE
- build_catalog.py validates without errors (with --allow-unverified); every record has a source;
  report places you could not verify and fields left empty on purpose.
```

BARS AND CAFÉS: take named amenity=bar|pub|cafe from OpenStreetMap (bars across the area except Volos city
and Evia; cafés within 20 km of the camp). Record a venue type only from a source (OSM cuisine tag, an
official name like "… Beach Bar" at confidence 0.8, or the venue's own site). Check which island a place is on:
OSM points near the Pelion tip may be on Skiathos (Koukounaries).

RESTAURANTS AND CAFÉS: import named amenity=restaurant|fast_food|cafe from OpenStreetMap for the whole guide
area (not Volos city, Evia or Skiathos); skip generic names, duplicates and names that clash with existing
aliases. Fill ratings from aggregator lists (Wanderlog Magnesia lists: Google + Tripadvisor; Evendo Pelion
lists), matching on name AND village; never overwrite an existing rating.

