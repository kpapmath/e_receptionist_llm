-- Schema version 2: practical services. Adds the 'medical' (hospital, health centre,
-- doctor, pharmacy) and 'atm' (ATM, bank) categories.
-- SQLite cannot change a CHECK constraint in place, so the table is rebuilt
-- (https://www.sqlite.org/lang_altertable.html#otheralter). Foreign keys are
-- switched off so dropping the old table does not cascade into aliases, hours or prices.

PRAGMA foreign_keys = OFF;
BEGIN;

CREATE TABLE places_new (
    id             TEXT PRIMARY KEY,
    category       TEXT NOT NULL CHECK (category IN
                   ('beach', 'attraction', 'village', 'trail', 'restaurant', 'cafe', 'bar', 'campsite',
                    'medical', 'atm')),
    name_el        TEXT NOT NULL,
    name_en        TEXT NOT NULL,
    lat            REAL NOT NULL,
    lon            REAL NOT NULL,
    access_lat     REAL,
    access_lon     REAL,
    access_kind    TEXT CHECK (access_kind IN ('entrance', 'parking', 'trailhead', 'centre')),
    description_el TEXT,
    description_en TEXT,
    accessibility  TEXT,
    seasonality    TEXT,
    review_status  TEXT NOT NULL CHECK (review_status IN ('reviewed', 'unverified')),
    checked_on     TEXT NOT NULL,
    source_id      TEXT REFERENCES sources(id)
);
INSERT INTO places_new SELECT * FROM places;
DROP TABLE places;
ALTER TABLE places_new RENAME TO places;

COMMIT;
PRAGMA foreign_keys = ON;
