-- Schema version 6: public transport. Bus, ferry and sea-taxi links between catalog
-- places, with dated timetables (KTEL Magnesia, ferry operators).

CREATE TABLE connections (
    id            TEXT PRIMARY KEY,
    mode          TEXT NOT NULL CHECK (mode IN ('bus', 'ferry', 'sea_taxi')),
    operator      TEXT NOT NULL DEFAULT '',  -- empty when the mode names it (KTEL)
    from_id       TEXT NOT NULL REFERENCES places(id),
    to_id         TEXT NOT NULL REFERENCES places(id),
    duration_min  INTEGER,
    duration_max  INTEGER,
    summary_el    TEXT NOT NULL,
    summary_en    TEXT NOT NULL,
    phone         TEXT,
    review_status TEXT NOT NULL CHECK (review_status IN ('reviewed', 'unverified')),
    source_id     TEXT NOT NULL REFERENCES sources(id),
    checked_on    TEXT NOT NULL
);

CREATE TABLE connection_times (
    id            INTEGER PRIMARY KEY,
    connection_id TEXT NOT NULL REFERENCES connections(id) ON DELETE CASCADE,
    valid_from    TEXT NOT NULL,
    valid_to      TEXT NOT NULL,
    weekdays      TEXT NOT NULL,         -- Monday = 0
    outbound      TEXT NOT NULL,         -- comma-separated HH:MM departures from from_id
    inbound       TEXT NOT NULL          -- comma-separated HH:MM departures from to_id
);
