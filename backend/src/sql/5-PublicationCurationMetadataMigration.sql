ALTER TABLE Publication
    ADD COLUMN sourcetype VARCHAR(20),
    ADD COLUMN primary_technique VARCHAR(80),
    ADD COLUMN primary_position VARCHAR(80),
    ADD COLUMN language VARCHAR(20),
    ADD COLUMN athletes JSONB,
    ADD COLUMN instructor VARCHAR(120),
    ADD COLUMN event_name VARCHAR(160),
    ADD COLUMN academy VARCHAR(160),
    ADD COLUMN level_target VARCHAR(30),
    ADD COLUMN curator_name VARCHAR(120),
    ADD COLUMN curated_at TIMESTAMPTZ,
    ADD COLUMN metadata_confidence JSONB;
