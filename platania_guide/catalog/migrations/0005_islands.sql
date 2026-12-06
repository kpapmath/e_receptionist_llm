-- Schema version 5: islands (Skiathos, Skopelos, Alonissos). Adds the 'island' category
-- and the getting_there_* text used instead of a road route.
-- The CHECK constraint is rebuilt as in 0002; foreign keys are off so the drop does not cascade.

PRAGMA foreign_keys = OFF;
BEGIN;

CREATE TABLE places_new (
    id                TEXT PRIMARY KEY,
    category          TEXT NOT NULL CHECK (category IN
                      ('beach', 'attraction', 'village', 'trail', 'restaurant', 'cafe', 'bar', 'campsite',
                       'medical', 'atm', 'island')),
    name_el           TEXT NOT NULL,
    name_en           TEXT NOT NULL,
    lat               REAL NOT NULL,
    lon               REAL NOT NULL,
    access_lat        REAL,
    access_lon        REAL,
    access_kind       TEXT CHECK (access_kind IN ('entrance', 'parking', 'trailhead', 'centre')),
    description_el    TEXT,
    description_en    TEXT,
    accessibility     TEXT,
    seasonality       TEXT,
    review_status     TEXT NOT NULL CHECK (review_status IN ('reviewed', 'unverified')),
    checked_on        TEXT NOT NULL,
    source_id         TEXT REFERENCES sources(id),
    google_rating     REAL CHECK (google_rating IS NULL OR google_rating BETWEEN 1 AND 5),
    google_reviews    INTEGER CHECK (google_reviews IS NULL OR google_reviews >= 0),
    google_checked_on TEXT,
    getting_there_el  TEXT,
    getting_there_en  TEXT
);
INSERT INTO places_new SELECT *, NULL, NULL FROM places;
DROP TABLE places;
ALTER TABLE places_new RENAME TO places;

COMMIT;
PRAGMA foreign_keys = ON;
