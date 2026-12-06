CREATE TABLE beach_profiles (
    beach_id TEXT PRIMARY KEY REFERENCES places(id) ON DELETE CASCADE,
    metadata TEXT NOT NULL CHECK (json_valid(metadata))
);
CREATE TABLE beach_sections (
    id TEXT PRIMARY KEY,
    beach_id TEXT NOT NULL REFERENCES beach_profiles(beach_id) ON DELETE CASCADE,
    venue_id TEXT REFERENCES places(id),
    metadata TEXT NOT NULL CHECK (json_valid(metadata)),
    UNIQUE (id, beach_id)
);
CREATE INDEX beach_sections_beach ON beach_sections(beach_id);
CREATE TABLE beach_evidence (
    id INTEGER PRIMARY KEY,
    beach_id TEXT NOT NULL REFERENCES beach_profiles(beach_id) ON DELETE CASCADE,
    section_id TEXT,
    source_id TEXT NOT NULL REFERENCES sources(id),
    attribute TEXT NOT NULL,
    available INTEGER CHECK (available IN (0, 1)),
    metadata TEXT NOT NULL CHECK (json_valid(metadata)),
    FOREIGN KEY (section_id, beach_id) REFERENCES beach_sections(id, beach_id) ON DELETE CASCADE
);
CREATE INDEX beach_evidence_subject ON beach_evidence(beach_id, section_id, attribute);
