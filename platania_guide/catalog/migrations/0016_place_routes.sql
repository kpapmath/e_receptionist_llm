-- Schema version 16: precomputed journeys from an origin (Camping Louisa) to each place, for
-- every way of travelling. Road, bicycle, motorbike and walking figures come from the local
-- Valhalla router with SRTM terrain data (climb, descent, steepest slope); boat figures are the
-- shortest sea path from the Platania jetty (around capes) with an estimated sea-taxi time.

CREATE TABLE place_routes (
    origin_id     TEXT NOT NULL,
    place_id      TEXT NOT NULL REFERENCES places(id) ON DELETE CASCADE,
    mode          TEXT NOT NULL CHECK (mode IN ('driving', 'motorbike', 'bicycle', 'walking', 'boat')),
    distance_km   REAL NOT NULL CHECK (distance_km >= 0),
    duration_min  REAL NOT NULL CHECK (duration_min >= 0),
    ascent_m      REAL CHECK (ascent_m IS NULL OR ascent_m >= 0),
    descent_m     REAL CHECK (descent_m IS NULL OR descent_m >= 0),
    max_slope_pct REAL CHECK (max_slope_pct IS NULL OR max_slope_pct >= 0),
    method        TEXT NOT NULL CHECK (method IN ('valhalla', 'sea_route')),
    computed_on   TEXT NOT NULL,
    PRIMARY KEY (origin_id, place_id, mode)
);
