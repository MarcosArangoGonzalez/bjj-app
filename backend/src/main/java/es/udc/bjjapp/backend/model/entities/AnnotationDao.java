package es.udc.bjjapp.backend.model.entities;

import org.springframework.data.jpa.repository.JpaRepository;

import java.util.List;

/**
 * Repository for {@link Annotation} entities.
 * <p>
 * Provides CRUD operations and custom queries for persisting LLM-generated
 * biomechanical feedback linked to publication frames (Phase 4).
 */
public interface AnnotationDao extends JpaRepository<Annotation, Long> {

    /**
     * Retrieves all annotations for a given publication, ordered by frame index.
     *
     * @param publicationId the publication ID
     * @return list of annotations, empty if none exist
     */
    List<Annotation> findByPublication_IdOrderByFrameIndexAsc(Long publicationId);

    void deleteByPublication_Id(Long publicationId);

    long countByPublication_Id(Long publicationId);

}
