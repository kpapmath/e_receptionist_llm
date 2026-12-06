-- Schema version 10: trail geometry for walking links. End point (one-way trails), one
-- point the trail passes (loops, out-and-back), and a page with the trail's own map.

ALTER TABLE places ADD COLUMN trail_end_lat REAL;
ALTER TABLE places ADD COLUMN trail_end_lon REAL;
ALTER TABLE places ADD COLUMN trail_via_lat REAL;
ALTER TABLE places ADD COLUMN trail_via_lon REAL;
ALTER TABLE places ADD COLUMN trail_url     TEXT;
