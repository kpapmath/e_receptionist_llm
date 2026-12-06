-- Schema version 3: Google Maps rating snapshot for restaurants, cafés and bars.
-- Used to order recommendation lists; always shown with the date it was read.

ALTER TABLE places ADD COLUMN google_rating     REAL CHECK (google_rating IS NULL OR google_rating BETWEEN 1 AND 5);
ALTER TABLE places ADD COLUMN google_reviews    INTEGER CHECK (google_reviews IS NULL OR google_reviews >= 0);
ALTER TABLE places ADD COLUMN google_checked_on TEXT;  -- ISO date the rating was read
