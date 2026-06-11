ALTER TABLE Publication
    ADD COLUMN IF NOT EXISTS vectorized BOOLEAN NOT NULL DEFAULT FALSE,
    ADD COLUMN IF NOT EXISTS knowledge_units_created BOOLEAN NOT NULL DEFAULT FALSE,
    ADD COLUMN IF NOT EXISTS rag_reviewed BOOLEAN NOT NULL DEFAULT FALSE,
    ADD COLUMN IF NOT EXISTS rag_enabled BOOLEAN NOT NULL DEFAULT FALSE,
    ADD COLUMN IF NOT EXISTS rag_reviewed_by BIGINT,
    ADD COLUMN IF NOT EXISTS rag_reviewed_at TIMESTAMPTZ,
    ADD COLUMN IF NOT EXISTS curated BOOLEAN NOT NULL DEFAULT FALSE,
    ADD COLUMN IF NOT EXISTS canonical_dataset BOOLEAN NOT NULL DEFAULT FALSE,
    ADD COLUMN IF NOT EXISTS dataset_batch_id VARCHAR(120),
    ADD COLUMN IF NOT EXISTS tree_id VARCHAR(160),
    ADD COLUMN IF NOT EXISTS tree_name VARCHAR(180),
    ADD COLUMN IF NOT EXISTS tree_type VARCHAR(60),
    ADD COLUMN IF NOT EXISTS tree_subtype VARCHAR(80),
    ADD COLUMN IF NOT EXISTS tree_path_names JSONB,
    ADD COLUMN IF NOT EXISTS clip_start_seconds DOUBLE PRECISION,
    ADD COLUMN IF NOT EXISTS clip_end_seconds DOUBLE PRECISION,
    ADD COLUMN IF NOT EXISTS primary_detected_class VARCHAR(60),
    ADD COLUMN IF NOT EXISTS sourcetype VARCHAR(20),
    ADD COLUMN IF NOT EXISTS primary_technique VARCHAR(80),
    ADD COLUMN IF NOT EXISTS primary_position VARCHAR(80),
    ADD COLUMN IF NOT EXISTS language VARCHAR(20),
    ADD COLUMN IF NOT EXISTS athletes JSONB,
    ADD COLUMN IF NOT EXISTS instructor VARCHAR(120),
    ADD COLUMN IF NOT EXISTS event_name VARCHAR(160),
    ADD COLUMN IF NOT EXISTS academy VARCHAR(160),
    ADD COLUMN IF NOT EXISTS level_target VARCHAR(30),
    ADD COLUMN IF NOT EXISTS curator_name VARCHAR(120),
    ADD COLUMN IF NOT EXISTS curated_at TIMESTAMPTZ,
    ADD COLUMN IF NOT EXISTS metadata_confidence JSONB,
    ADD COLUMN IF NOT EXISTS combat_story JSONB;

ALTER TABLE Tag
    ALTER COLUMN name TYPE VARCHAR(80);

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint WHERE conname = 'fk_publication_ragreviewedby'
    ) THEN
        ALTER TABLE Publication
            ADD CONSTRAINT FK_Publication_RagReviewedBy
                FOREIGN KEY (rag_reviewed_by) REFERENCES Users(id) ON DELETE SET NULL;
    END IF;
END $$;

CREATE TABLE IF NOT EXISTS processing_jobs (
    id BIGSERIAL PRIMARY KEY,
    publication_id BIGINT NOT NULL REFERENCES Publication(id) ON DELETE CASCADE,
    type VARCHAR(40) NOT NULL,
    status VARCHAR(30) NOT NULL DEFAULT 'pending',
    attempts INT NOT NULL DEFAULT 0,
    error_message TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    started_at TIMESTAMPTZ,
    finished_at TIMESTAMPTZ
);

CREATE INDEX IF NOT EXISTS idx_processing_jobs_status ON processing_jobs (status);
CREATE INDEX IF NOT EXISTS idx_processing_jobs_publication ON processing_jobs (publication_id);

CREATE TABLE IF NOT EXISTS dataset_processing_checkpoint (
    id BIGSERIAL PRIMARY KEY,
    batch_id VARCHAR(120) NOT NULL,
    publication_id BIGINT NOT NULL REFERENCES Publication(id) ON DELETE CASCADE,
    tree_id VARCHAR(160),
    status VARCHAR(30) NOT NULL DEFAULT 'queued',
    attempts INT NOT NULL DEFAULT 0,
    last_error TEXT,
    started_at TIMESTAMPTZ,
    finished_at TIMESTAMPTZ,
    checkpoint_payload JSONB,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT DatasetCheckpointBatchPublicationUnique UNIQUE (batch_id, publication_id)
);

CREATE INDEX IF NOT EXISTS DatasetCheckpointBatchStatusIndex ON dataset_processing_checkpoint (batch_id, status);
CREATE INDEX IF NOT EXISTS DatasetCheckpointPublicationIndex ON dataset_processing_checkpoint (publication_id);

INSERT INTO users (username, password, firstname, lastname, email, belt, role)
VALUES (
    'ADMIN',
    '$2a$10$7EqJtq98hPqEX7fNZaFWoO5Yw5vZQn9Pj8xjM8f6k9Wf0bU4fS9p2',
    'App',
    'Canon',
    'admin@bjjapp.local',
    'BLACK',
    2
)
ON CONFLICT (username) DO NOTHING;
