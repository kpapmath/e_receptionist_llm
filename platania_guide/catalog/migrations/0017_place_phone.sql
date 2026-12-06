-- Schema version 17: a contact telephone for places (restaurants, cafés, bars, rentals), with the
-- source that publishes it and the date it was read. Several numbers are separated by commas.

ALTER TABLE places ADD COLUMN phone TEXT;
ALTER TABLE places ADD COLUMN phone_source_id TEXT;
ALTER TABLE places ADD COLUMN phone_checked_on TEXT;
