-- Schema version 12: places to eat or drink near a beach that the catalog does not list
-- (comma-separated: restaurant, canteen, beach_bar). Catalog eateries are matched by distance.

ALTER TABLE places ADD COLUMN food_nearby TEXT NOT NULL DEFAULT '';
