package es.udc.bjjapp.backend.model.entities;

import org.springframework.data.jpa.repository.JpaRepository;

public interface KnowledgeChunkDao extends JpaRepository<KnowledgeChunk, Long>, CustomizedKnowledgeChunkDao {
}
