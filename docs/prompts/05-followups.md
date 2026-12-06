# 5 · Follow-ups and filters

```text
Implement platania_guide/personalize.py: clickable multiple-choice questions under list answers.
The guide answers immediately and offers follow-ups; the browser keeps choices in context.prefs and
sends them back. clean() keeps only known group ids and option ids (single-choice groups keep one),
so the browser cannot inject anything.

GROUPS (id → multi?, options) and FOR_TOPIC (which groups each answer shows, in order):
- restaurant: food (seafood, grill, taverna), distance, order (rating, distance), dietary, cuisine,
  venue_features. cafe/bar: distance, order, venue_features.
- beach: beach_vibe, beach_access, distance, beach_facility.
- trail: trail_length, trail_start (no distance question). activity: activity_type, distance. village:
  village_type, distance. island: island_trip. attraction, atm: distance. rental: rental_kind,
  distance. event: event_kind, event_when. medical: medical_need, distance. directions: mode.
  transit: when. cost: party. outing: stage 7.

VENUE TYPE ("What type of establishment?") — per topic, only types that eligible catalog places have
(establishment classes), left out when fewer than two places are documented or fewer than two types remain;
a choice already made stays visible:
- restaurant: traditional tavern, seafood, meze, by the sea, pizzeria, hotel restaurant, winery.
- cafe: beach café, coffee shop, bakery. bar: beach bar, cocktail bar, beach club, wine bar, nightclub,
  live music.

DISTANCE ("How far are you willing to go?")
- Up to 1, 2, 5, 10, 15, 30 km; bands 1–5, 5–15, 15–30 km; over 30 km; anywhere. A band keeps
  places at least the lower and at most the upper distance (route distance when available).
  Keep legacy ids ("walk" = 2 km, "short_drive" = 15 km) working.

BEACH TYPE ("What kind of beach do you prefer?") — three kinds that never overlap, plus any:
- organised "Organised: sunbeds, umbrellas or a beach bar": dated facility evidence of umbrellas,
  sunbeds, furniture, equipped/full-service, beach club or resort section, OR a recorded canteen or
  beach bar.
- taverna "Natural, with a taverna nearby": not organised, but has food: a sourced shoreline
  taverna/restaurant, a recorded food_nearby, or a reviewed restaurant within 300 m straight-line of
  the beach point (catalog/food.py).
- quiet "Quiet and natural, no facilities": neither. any "Any beach".
- Accept the old id with_food (any beach with food) from earlier conversations without offering it.

GETTING THERE (beach_access): car, motorbike, bicycle, foot_boat ("On foot (walking paths)"),
boat, any. travel_mode() maps the choice to driving|motorbike|bicycle|walking|boat. Distances,
filters and sorting use that mode's journeys (stage 6):
- car/motorbike/bicycle exclude beaches no road reaches; boat lists only beaches with a sea route.
- On foot: walking-path distances; distance buttons become round-trip choices (up to 2, 4, 10, 20,
  30 km; 2–10, 10–30 km round trip); every choice, "any" and "expand search" are capped at a 30 km
  round trip (15 km each way).
- Line texts: motorbike "{km} km by motorbike, about {min} min"; bicycle "{km} km by bicycle, about
  {min} min, {up} m of climbing, steepest stretch about {slope}%" (drop parts without data);
  walking "{km} km on foot"; boat "about {km} km by sea from the Platania jetty, about {min} min".
- Advice notes per mode: on foot — at least 1.5 L water per person, hat, sun cream, light clothes
  plus a layer, sturdy shoes or trail sandals (no flip-flops), swim shoes, start early, tell someone
  the route; bicycle — steep winding roads, check the climb, e-bike helps, helmet, water, lights,
  avoid heat; motorbike — helmet required, narrow roads, gravel, animals, buses on bends; boat —
  sea taxis on request in summer, agree time/return/price, check wind and sea (meltemi), life
  jackets, water, sun protection, swim shoes. Drop the road-conditions note for walkers and boats.
- Map links use the matching Google travel mode (walking, bicycling, driving).

ACCEPTANCE
- Tests: clean() drops unknown values; each band filters correctly; each beach is exactly one of
  organised/taverna/quiet; walking cap; bicycle text with climb and slope; boat list only sea-route beaches.
```
