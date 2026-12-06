-- Schema version 9: menu extracts for restaurants, cafés and bars. Items either come from
-- the venue's own menu (with a price) or are dishes guests mention in reviews (from_reviews = 1).

CREATE TABLE menu_items (
    place_id     TEXT NOT NULL REFERENCES places(id) ON DELETE CASCADE,
    position     INTEGER NOT NULL,
    section      TEXT NOT NULL CHECK (section IN
                 ('starter', 'salad', 'main', 'fish', 'seafood', 'meat', 'pasta', 'dessert', 'drink', 'other')),
    name_el      TEXT NOT NULL,
    name_en      TEXT NOT NULL,
    price_eur    REAL CHECK (price_eur IS NULL OR price_eur >= 0),
    unit_el      TEXT,
    unit_en      TEXT,
    from_reviews INTEGER NOT NULL DEFAULT 0,
    source_url   TEXT,
    checked_on   TEXT NOT NULL,
    PRIMARY KEY (place_id, position)
);
