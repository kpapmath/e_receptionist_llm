# 7 · Day-out planner

```text
Implement Guide.outing(): "Plan your day" builds a round trip that starts and ends at Camping Louisa.

CHOICES (follow-up groups)
- interests (multi): beach, food, bars, nightlife, walk, villages, sights, islands, activities
  (mapped to catalog categories).
- when: today, tomorrow, saturday, sunday. outing_hours: 2, 4, 6, 8, 10. outing_stops: 1–4.
- outing_mode: driving or walking (walking skips the driving distance question and starts with a
  2 km route limit).
- outing_distance (driving, camp → each stop, straight-line to the stop's route point): up to 5,
  10, 15, 20, 30, 40, 50, 60 km; bands 5–15, 15–30, 30–60 km; any distance within the area.
- outing_first_stop: any, or up to 1, 2, 5, 10, 15, 20, 30, 45 km in the chosen mode.
  Both applicable limits must pass.

PLANNING
- Candidates: category from interests, eligible, open on the day where hours exist, not blocked by
  dated closures, reachable in the mode.
- Build the plan with route distances and times between stops, an approximate visit time per
  category, and the return leg, all within the time budget. Return fewer stops when a full plan
  does not fit; a nearest-first pass can recover a plan with more stops.
- "Try another plan" keeps the choices and varies eligible stops (randomized among close
  candidates); repeats are possible.
- Islands appear as separate ideas with a pointer to boat connections, never inside a timed
  mainland plan. A timed plan needs a working router; otherwise say so.
- Reply: each leg with km and minutes, the return leg, total time, map links, follow-ups.

ACCEPTANCE
- Tests for each limit and band, the first-stop limit, time budget, fewer-stops fallback, islands
  kept separate, "try another plan" variation, router down.
```
