ALTER TABLE places ADD COLUMN food_source_id TEXT REFERENCES sources(id);
