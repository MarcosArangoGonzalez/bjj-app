package es.udc.bjjapp.backend.model.entities;

import org.springframework.data.jpa.repository.JpaRepository;

import java.util.List;
import java.util.Optional;

public interface KnowledgeUnitDao extends JpaRepository<KnowledgeUnit, Long> {

    List<KnowledgeUnit> findByPublication_IdOrderByIdAsc(Long publicationId);

    Optional<KnowledgeUnit> findByKnowledgeUnitId(String knowledgeUnitId);

    void deleteByPublication_Id(Long publicationId);
}
