-- Schema version 8: ratings from review sites other than Google (Tripadvisor, Restaurant Guru...).
-- Shown with their source, review count and the date they were read.

CREATE TABLE place_ratings (
    place_id   TEXT NOT NULL REFERENCES places(id) ON DELETE CASCADE,
    position   INTEGER NOT NULL,         -- 0 = shown first
    source     TEXT NOT NULL,
    value      REAL NOT NULL,
    scale      REAL NOT NULL DEFAULT 5,
    count      INTEGER,
    url        TEXT,
    checked_on TEXT NOT NULL,
    PRIMARY KEY (place_id, position)
);
