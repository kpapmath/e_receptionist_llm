CREATE TABLE establishment_profiles (
    place_id TEXT PRIMARY KEY REFERENCES places(id) ON DELETE CASCADE,
    metadata TEXT NOT NULL CHECK (json_valid(metadata))
);
CREATE TABLE establishment_evidence (
    id INTEGER PRIMARY KEY,
    place_id TEXT NOT NULL REFERENCES establishment_profiles(place_id) ON DELETE CASCADE,
    source_id TEXT NOT NULL REFERENCES sources(id),
    attribute TEXT NOT NULL,
    metadata TEXT NOT NULL CHECK (json_valid(metadata))
);
CREATE INDEX establishment_evidence_lookup ON establishment_evidence(place_id, attribute);
CREATE TABLE poi_external_ids (
    provider TEXT NOT NULL,
    external_id TEXT NOT NULL,
    place_id TEXT NOT NULL REFERENCES places(id) ON DELETE CASCADE,
    source_id TEXT NOT NULL REFERENCES sources(id),
    metadata TEXT NOT NULL CHECK (json_valid(metadata)),
    PRIMARY KEY (provider, external_id)
);
CREATE INDEX poi_external_ids_place ON poi_external_ids(place_id);
CREATE TABLE poi_relationships (
    place_id TEXT NOT NULL REFERENCES places(id) ON DELETE CASCADE,
    related_place_id TEXT NOT NULL REFERENCES places(id),
    kind TEXT NOT NULL,
    source_id TEXT NOT NULL REFERENCES sources(id),
    metadata TEXT NOT NULL CHECK (json_valid(metadata)),
    PRIMARY KEY (place_id, related_place_id, kind)
);
CREATE TABLE review_insights (
    place_id TEXT PRIMARY KEY REFERENCES places(id) ON DELETE CASCADE,
    expires_at TEXT NOT NULL,
    aggregate TEXT NOT NULL CHECK (json_valid(aggregate))
);
