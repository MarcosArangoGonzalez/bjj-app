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
