-- Schema version 1: places, aliases, hours, prices, notices, sources.
-- Every verified fact carries a source_id and a checked_on date.

CREATE TABLE meta (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE TABLE sources (
    id           TEXT PRIMARY KEY,
    url          TEXT NOT NULL,
    title        TEXT NOT NULL,
    kind         TEXT NOT NULL CHECK (kind IN ('municipality', 'business', 'map', 'campsite', 'other')),
    checked_on   TEXT NOT NULL,          -- ISO date the page was read
    published_on TEXT                    -- ISO date of publication, if known
);

CREATE TABLE places (
    id             TEXT PRIMARY KEY,     -- stable slug, never reused
    category       TEXT NOT NULL CHECK (category IN
                   ('beach', 'attraction', 'village', 'trail', 'restaurant', 'cafe', 'bar', 'campsite')),
    name_el        TEXT NOT NULL,
    name_en        TEXT NOT NULL,
    lat            REAL NOT NULL,
    lon            REAL NOT NULL,
    access_lat     REAL,                 -- entrance or parking, used as the route end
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

CREATE TABLE aliases (
    place_id TEXT NOT NULL REFERENCES places(id) ON DELETE CASCADE,
    alias    TEXT NOT NULL,
    key      TEXT NOT NULL,              -- text.search_key(alias)
    PRIMARY KEY (place_id, key)
);
CREATE INDEX aliases_key ON aliases(key);

CREATE TABLE opening_hours (
    id           INTEGER PRIMARY KEY,
    place_id     TEXT NOT NULL REFERENCES places(id) ON DELETE CASCADE,
    season_start TEXT NOT NULL DEFAULT '01-01',   -- MM-DD, inclusive
    season_end   TEXT NOT NULL DEFAULT '12-31',   -- MM-DD, inclusive; may wrap the year
    weekdays     TEXT NOT NULL DEFAULT '0123456', -- Monday = 0
    opens        TEXT,                            -- HH:MM, NULL with closed=1
    closes       TEXT,
    closed       INTEGER NOT NULL DEFAULT 0,
    source_id    TEXT NOT NULL REFERENCES sources(id),
    checked_on   TEXT NOT NULL
);

CREATE TABLE prices (
    id              INTEGER PRIMARY KEY,
    place_id        TEXT NOT NULL REFERENCES places(id) ON DELETE CASCADE,
    kind            TEXT NOT NULL CHECK (kind IN
                    ('food', 'drink', 'admission', 'parking', 'beach_equipment', 'transport', 'other')),
    item_el         TEXT NOT NULL,
    item_en         TEXT NOT NULL,
    low_eur         REAL NOT NULL CHECK (low_eur >= 0),
    high_eur        REAL NOT NULL CHECK (high_eur >= low_eur),
    unit            TEXT NOT NULL CHECK (unit IN ('per_person', 'per_item', 'per_vehicle', 'per_set', 'per_group')),
    people_per_unit INTEGER NOT NULL DEFAULT 1 CHECK (people_per_unit >= 1),
    shared          INTEGER NOT NULL DEFAULT 0,
    valid_from      TEXT,
    valid_to        TEXT,
    is_sample       INTEGER NOT NULL DEFAULT 0,
    source_id       TEXT NOT NULL REFERENCES sources(id),
    checked_on      TEXT NOT NULL
);

CREATE TABLE notices (
    id           TEXT PRIMARY KEY,
    place_id     TEXT REFERENCES places(id) ON DELETE CASCADE,
    kind         TEXT NOT NULL CHECK (kind IN ('closure', 'access', 'event')),
    modes        TEXT NOT NULL DEFAULT 'driving,walking',  -- affected travel modes
    title_el     TEXT NOT NULL,
    title_en     TEXT NOT NULL,
    valid_from   TEXT NOT NULL,
    valid_to     TEXT,
    source_id    TEXT NOT NULL REFERENCES sources(id),
    checked_on   TEXT NOT NULL
);
