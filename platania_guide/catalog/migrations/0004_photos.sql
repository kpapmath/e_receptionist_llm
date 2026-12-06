-- Schema version 4: place photos. Files live in the photos directory
-- (catalog.photos_dir); each row keeps the credit and licence it is shown with.

CREATE TABLE photos (
    place_id   TEXT NOT NULL REFERENCES places(id) ON DELETE CASCADE,
    position   INTEGER NOT NULL,            -- 0 = shown first
    file       TEXT NOT NULL,               -- file name inside the photos directory
    credit     TEXT NOT NULL,               -- author, as the licence requires
    license    TEXT NOT NULL,               -- e.g. CC BY-SA 4.0, or "used with permission"
    source_url TEXT,                        -- page the photo and licence were taken from
    checked_on TEXT NOT NULL,
    PRIMARY KEY (place_id, position)
);
