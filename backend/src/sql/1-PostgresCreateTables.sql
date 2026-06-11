-- 1. Activate pgvector extension (required for embedding support)
CREATE EXTENSION IF NOT EXISTS vector;

-- 2. Users table
CREATE TABLE Users (
    id BIGINT GENERATED ALWAYS AS IDENTITY,
    username VARCHAR(60) NOT NULL,
    password VARCHAR(60) NOT NULL,
    firstname VARCHAR(60) NOT NULL,
    lastname VARCHAR(60) NOT NULL,
    email VARCHAR(60) NOT NULL,
    belt VARCHAR(20) NOT NULL DEFAULT 'WHITE',
    role SMALLINT NOT NULL,
    CONSTRAINT UsersPK PRIMARY KEY (id),
    CONSTRAINT UserNameUniqueKey UNIQUE (username),
    CONSTRAINT UserEmailUniqueKey UNIQUE (email)
);

-- 3. Tags table (BJJ technique names)
CREATE TABLE Tag (
    id BIGINT GENERATED ALWAYS AS IDENTITY,
    name VARCHAR(80) NOT NULL,
    CONSTRAINT TagPK PRIMARY KEY (id),
    CONSTRAINT TagNameUnique UNIQUE (name)
);

-- 4. Publications table
CREATE TABLE Publication (
    id BIGINT GENERATED ALWAYS AS IDENTITY,
    title VARCHAR(60) NOT NULL,
    description TEXT NOT NULL,
    videourl VARCHAR(255) NOT NULL,
    status VARCHAR(20) NOT NULL,
    published BOOLEAN NOT NULL DEFAULT FALSE,
    vectorized BOOLEAN NOT NULL DEFAULT FALSE,
    knowledge_units_created BOOLEAN NOT NULL DEFAULT FALSE,
    rag_reviewed BOOLEAN NOT NULL DEFAULT FALSE,
    rag_enabled BOOLEAN NOT NULL DEFAULT FALSE,
    rag_reviewed_by BIGINT,
    rag_reviewed_at TIMESTAMPTZ,
    curated BOOLEAN NOT NULL DEFAULT FALSE,
    canonical_dataset BOOLEAN NOT NULL DEFAULT FALSE,
    dataset_batch_id VARCHAR(120),
    tree_id VARCHAR(160),
    tree_name VARCHAR(180),
    tree_type VARCHAR(60),
    tree_subtype VARCHAR(80),
    tree_path_names JSONB,
    clip_start_seconds DOUBLE PRECISION,
    clip_end_seconds DOUBLE PRECISION,
    primary_detected_class VARCHAR(60),
    sourcetype VARCHAR(20),
    primary_technique VARCHAR(80),
    primary_position VARCHAR(80),
    language VARCHAR(20),
    athletes JSONB,
    instructor VARCHAR(120),
    event_name VARCHAR(160),
    academy VARCHAR(160),
    level_target VARCHAR(30),
    curator_name VARCHAR(120),
    curated_at TIMESTAMPTZ,
    metadata_confidence JSONB,
    combat_story JSONB,
    userid BIGINT NOT NULL,
    createdat TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updatedat TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    embedding vector(384),
    CONSTRAINT PublicationPK PRIMARY KEY (id),
    CONSTRAINT PublicationAuthorFK FOREIGN KEY (userid) REFERENCES Users(id) ON DELETE CASCADE,
    CONSTRAINT PublicationRagReviewedByFK FOREIGN KEY (rag_reviewed_by) REFERENCES Users(id) ON DELETE SET NULL
);

-- 5. Many-to-Many join table between Publication and Tag
CREATE TABLE PublicationTag (
    publicationid BIGINT NOT NULL,
    tagid BIGINT NOT NULL,
    CONSTRAINT PublicationTagPK PRIMARY KEY (publicationid, tagid),
    CONSTRAINT FK_Publication FOREIGN KEY (publicationid) REFERENCES Publication(id) ON DELETE CASCADE,
    CONSTRAINT FK_Tag FOREIGN KEY (tagid) REFERENCES Tag(id) ON DELETE CASCADE
);

-- 6. Indexes
CREATE INDEX UserIndexByUserName ON Users (username);
CREATE INDEX PublicationIndexByUserId ON Publication (userid);
CREATE INDEX PublicationRagEligibleIndex ON Publication (rag_enabled, vectorized, status)
    WHERE rag_enabled = TRUE;
-- HNSW index for semantic search (cosine similarity)
CREATE INDEX PublicationEmbeddingIndex ON Publication USING hnsw (embedding vector_cosine_ops);

-- Canonical Knowledge Units derived from processed publications.
-- Postgres is the auditable source of truth; ChromaDB is a rebuildable index.
CREATE TABLE knowledge_unit (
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

CREATE INDEX KnowledgeUnitPublicationIndex ON knowledge_unit (publicationid);
CREATE INDEX KnowledgeUnitUnitTypeIndex ON knowledge_unit (unit_type);

-- 7. Knowledge base chunks for RAG
CREATE TABLE knowledge_chunk (
    id BIGINT GENERATED ALWAYS AS IDENTITY,
    content TEXT NOT NULL,
    category VARCHAR(60) NOT NULL,
    embedding vector(384),
    CONSTRAINT KnowledgeChunkPK PRIMARY KEY (id)
);

-- HNSW index for semantic search within a category
CREATE INDEX KnowledgeChunkEmbeddingIndex ON knowledge_chunk USING hnsw (embedding vector_cosine_ops);
-- B-tree index for the hard pre-filter by category (applied before vector arithmetic)
CREATE INDEX KnowledgeChunkCategoryIndex ON knowledge_chunk (category);

-- 8. Persistent processing queue for local/batch workers
CREATE TABLE processing_jobs (
    id BIGINT GENERATED ALWAYS AS IDENTITY,
    publication_id BIGINT NOT NULL,
    type VARCHAR(40) NOT NULL,
    status VARCHAR(30) NOT NULL DEFAULT 'pending',
    attempts INT NOT NULL DEFAULT 0,
    error_message TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    started_at TIMESTAMPTZ,
    finished_at TIMESTAMPTZ,
    CONSTRAINT ProcessingJobPK PRIMARY KEY (id),
    CONSTRAINT ProcessingJobPublicationFK FOREIGN KEY (publication_id) REFERENCES Publication(id) ON DELETE CASCADE
);

CREATE INDEX idx_processing_jobs_status ON processing_jobs (status);
CREATE INDEX idx_processing_jobs_publication ON processing_jobs (publication_id);

-- 9. Dataset checkpoints make batch runs resumable and auditable.
CREATE TABLE dataset_processing_checkpoint (
    id BIGINT GENERATED ALWAYS AS IDENTITY,
    batch_id VARCHAR(120) NOT NULL,
    publication_id BIGINT NOT NULL,
    tree_id VARCHAR(160),
    status VARCHAR(30) NOT NULL DEFAULT 'queued',
    attempts INT NOT NULL DEFAULT 0,
    last_error TEXT,
    started_at TIMESTAMPTZ,
    finished_at TIMESTAMPTZ,
    checkpoint_payload JSONB,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT DatasetCheckpointPK PRIMARY KEY (id),
    CONSTRAINT DatasetCheckpointPublicationFK FOREIGN KEY (publication_id) REFERENCES Publication(id) ON DELETE CASCADE,
    CONSTRAINT DatasetCheckpointBatchPublicationUnique UNIQUE (batch_id, publication_id)
);

CREATE INDEX DatasetCheckpointBatchStatusIndex ON dataset_processing_checkpoint (batch_id, status);
CREATE INDEX DatasetCheckpointPublicationIndex ON dataset_processing_checkpoint (publication_id);

-- 10. Annotation table for LLM-generated biomechanical feedback (Phase 4)
CREATE TABLE annotation (
    id BIGINT GENERATED ALWAYS AS IDENTITY,
    publicationid BIGINT NOT NULL,
    frameindex INT NOT NULL,
    timestampseconds DOUBLE PRECISION NOT NULL,
    detectedclass VARCHAR(60) NOT NULL,
    confidence DOUBLE PRECISION,
    jointangles JSONB,
    feedback TEXT NOT NULL,
    suggestedtags JSONB,
    playerrole VARCHAR(30),
    createdat TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT AnnotationPK PRIMARY KEY (id),
    CONSTRAINT AnnotationPublicationFK FOREIGN KEY (publicationid) REFERENCES Publication(id) ON DELETE CASCADE,
    CONSTRAINT AnnotationUniqueFramePerPublication UNIQUE (publicationid, frameindex)
);

-- Composite index for querying and ordering by frame within a publication
-- (The UNIQUE constraint also serves as an index, but explicit index optimizes queries)
CREATE INDEX AnnotationIndexByPublicationFrame ON annotation (publicationid, frameindex);
