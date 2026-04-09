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
    name VARCHAR(30) NOT NULL,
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
    curated BOOLEAN NOT NULL DEFAULT FALSE,
    primary_detected_class VARCHAR(60),
    combat_story JSONB,
    userid BIGINT NOT NULL,
    createdat TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updatedat TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    embedding vector(384),
    CONSTRAINT PublicationPK PRIMARY KEY (id),
    CONSTRAINT PublicationAuthorFK FOREIGN KEY (userid) REFERENCES Users(id) ON DELETE CASCADE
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
-- HNSW index for semantic search (cosine similarity)
CREATE INDEX PublicationEmbeddingIndex ON Publication USING hnsw (embedding vector_cosine_ops);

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

-- 8. Annotation table for LLM-generated biomechanical feedback (Phase 4)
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
