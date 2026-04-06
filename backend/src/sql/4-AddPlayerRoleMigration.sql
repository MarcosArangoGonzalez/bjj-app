-- Phase 5D: add player_role column to annotation table
-- Values: ATTACKER_TOP | DEFENDER_BOTTOM | ATTACKER_BOTTOM | DEFENDER_TOP | NEUTRAL
-- Derived from ViCoS dataset suffix convention (suffix 1/2) + geometry confirmation.
ALTER TABLE annotation
    ADD COLUMN IF NOT EXISTS playerrole VARCHAR(30);
