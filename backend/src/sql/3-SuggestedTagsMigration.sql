-- Phase 5D: Add suggested_tags JSONB column to annotation table
-- Contains up to 3 ranked technique suggestions [{tag, confidence}]
ALTER TABLE annotation
    ADD COLUMN IF NOT EXISTS suggestedtags JSONB;
