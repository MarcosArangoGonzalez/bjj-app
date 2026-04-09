ALTER TABLE Publication
    ADD COLUMN IF NOT EXISTS curated BOOLEAN NOT NULL DEFAULT FALSE;

COMMENT ON COLUMN Publication.curated IS
    'RAG Sprint 3: functional flag for validated/curated knowledge. curated_at remains audit metadata.';
