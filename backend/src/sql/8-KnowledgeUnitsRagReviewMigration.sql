ALTER TABLE Publication
    ADD COLUMN IF NOT EXISTS knowledge_units_created BOOLEAN NOT NULL DEFAULT FALSE,
    ADD COLUMN IF NOT EXISTS rag_reviewed BOOLEAN NOT NULL DEFAULT FALSE,
    ADD COLUMN IF NOT EXISTS rag_enabled BOOLEAN NOT NULL DEFAULT FALSE,
    ADD COLUMN IF NOT EXISTS rag_reviewed_by BIGINT,
    ADD COLUMN IF NOT EXISTS rag_reviewed_at TIMESTAMPTZ;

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

CREATE TABLE IF NOT EXISTS knowledge_unit (
    id BIGINT GENERATED ALWAYS AS IDENTITY,
    knowledge_unit_id VARCHAR(180) NOT NULL,
    publicationid BIGINT NOT NULL,
    unit_type VARCHAR(40) NOT NULL,
    source_type VARCHAR(40),
    content TEXT NOT NULL,
    metadata JSONB,
    embedding_version VARCHAR(80) NOT NULL,
    metadata_version VARCHAR(40) NOT NULL,
    createdat TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updatedat TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT KnowledgeUnitPK PRIMARY KEY (id),
    CONSTRAINT KnowledgeUnitUniqueId UNIQUE (knowledge_unit_id),
    CONSTRAINT KnowledgeUnitPublicationFK FOREIGN KEY (publicationid) REFERENCES Publication(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS KnowledgeUnitPublicationIndex ON knowledge_unit (publicationid);
CREATE INDEX IF NOT EXISTS KnowledgeUnitUnitTypeIndex ON knowledge_unit (unit_type);
CREATE INDEX IF NOT EXISTS PublicationRagEligibleIndex ON Publication (rag_enabled, vectorized, status)
    WHERE rag_enabled = TRUE;

COMMENT ON COLUMN Publication.knowledge_units_created IS
    'True when canonical Knowledge Units have been generated from the completed analysis.';
COMMENT ON COLUMN Publication.rag_reviewed IS
    'True when a PROFESSOR or ADMIN has reviewed the publication for RAG eligibility.';
COMMENT ON COLUMN Publication.rag_enabled IS
    'True when reviewed content is eligible for Chroma/RAG indexing.';
