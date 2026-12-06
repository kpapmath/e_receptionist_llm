# 6 · Routing, terrain and stored journeys

```text
ROUTER (platania_guide/routing.py)
- Router protocol: route(origin, dest, mode, locale, elevation=False) → RouteResult {mode,
  distance_km, duration_min, steps, ascent_m, descent_m, max_slope_pct}; raises RouteUnavailable.
- ValhallaRouter: POST /route with costing auto (driving), motorcycle (motorbike), bicycle,
  pedestrian (walking); directions in the guest's language (route_locales). NullRouter when
  routing is off.
- Elevation: the graph has no terrain data, so sample heights along the returned polyline6 shape
  with POST /height {encoded_polyline, shape_format polyline6, resample_distance 30}. Heights ≤ -500
  mean no data. elevation_stats(): smooth with a 5-sample (≈150 m) moving average, then total climb,
  total descent and steepest slope % over a 150 m window.
- maps.py: directions_url(origin, dest, mode) → Google Maps directions link with travelmode.

VALHALLA SETUP (scripts/valhalla.sh)
- build: download the Greece OSM extract (Geofabrik), build tiles in Docker, write EXTRACT_DATE.
- elevation: download SRTM 1-arc-second "skadi" tiles N38E022, N38E023, N39E022, N39E023 into
  data/valhalla/elevation_data/N3x/ (AWS elevation-tiles-prod). serve / stop.

STORED JOURNEYS (scripts/compute_routes.py → data/seed/routes.yaml → place_routes table)
- For every place and each land mode (driving, motorbike, bicycle, walking) from Camping Louisa:
  route with elevation, store distance, time, climb, descent, max slope, method valhalla, date.
  Run in a thread pool; skip islands.
- Boats: read the .hgt tiles directly (big-endian int16, 3601×3601, row = (lat_top − lat)·3600,
  col = (lon − lon_left)·3600; heights ≤ 0 are sea — the tiles include sea depths). Build a sea grid
  of 0.001° cells around Platania, Dijkstra with 8 neighbours from the jetty's nearest sea cell.
  A beach's sea point is the nearest reachable sea cell within ~600 m. Keep beaches 0.5–30 km by
  sea; never shorter than the straight line; time = km / 25 km/h + 5 min; method sea_route.
- The guide reads stored journeys first (no router needed for answers from the camp) and routes
  live, cached, from other origins.

ACCEPTANCE
- Unit tests for elevation_stats (no-data, flat, steep), the router with a fake HTTP server,
  stored journeys used without router calls; a script run prints counts per mode and how many have
  terrain data; boat routes go around capes (no straight lines over land).
```
