-- Phase 5C Migration: Data Flywheel support
-- Add vectorization tracking to Publication table
-- Add metadata columns to knowledge_chunk table

-- 1. Extend Publication table for Data Flywheel
ALTER TABLE Publication
  ADD COLUMN IF NOT EXISTS vectorized BOOLEAN NOT NULL DEFAULT FALSE,
  ADD COLUMN IF NOT EXISTS primary_detected_class VARCHAR(60);

-- Create index for querying publications pending vectorization
CREATE INDEX IF NOT EXISTS PublicationVectorizedIndex ON Publication (vectorized)
  WHERE vectorized = FALSE;

-- 2. Extend knowledge_chunk table for phase 5C RAG enhancements
ALTER TABLE knowledge_chunk
  ADD COLUMN IF NOT EXISTS technique_family VARCHAR(40),
  ADD COLUMN IF NOT EXISTS source VARCHAR(30) NOT NULL DEFAULT 'MANUAL',
  ADD COLUMN IF NOT EXISTS publication_id BIGINT;

-- Add foreign key constraint for publication_id (optional relationship)
ALTER TABLE knowledge_chunk
  ADD CONSTRAINT FK_KnowledgeChunk_Publication
    FOREIGN KEY (publication_id) REFERENCES Publication(id) ON DELETE SET NULL;

-- Create index for querying knowledge chunks by source
CREATE INDEX IF NOT EXISTS KnowledgeChunkSourceIndex ON knowledge_chunk (source);

-- Create index for querying knowledge chunks by technique_family
CREATE INDEX IF NOT EXISTS KnowledgeChunkTechniqueFamilyIndex ON knowledge_chunk (technique_family);

-- Comments for documentation
COMMENT ON COLUMN Publication.vectorized IS
  'Phase 5C: Tracks whether publication content has been vectorized to ChromaDB (Data Flywheel)';

COMMENT ON COLUMN Publication.primary_detected_class IS
  'Phase 5C: Primary BJJ technique detected by AI analysis (e.g., ''armbar'', ''triangle'')';

COMMENT ON COLUMN knowledge_chunk.technique_family IS
  'Phase 5C: Technique family (e.g., ''joint_lock'', ''choke'', ''takedown'', ''position'')';

COMMENT ON COLUMN knowledge_chunk.source IS
  'Phase 5C: Content source (''MANUAL'', ''USER_VALIDATED'', ''PDF_GOLD_STANDARD'')';

COMMENT ON COLUMN knowledge_chunk.publication_id IS
  'Phase 5C: Optional link to originating publication for user-generated knowledge';
