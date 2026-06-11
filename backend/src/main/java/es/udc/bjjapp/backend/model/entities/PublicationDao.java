package es.udc.bjjapp.backend.model.entities;

import org.springframework.data.jpa.repository.JpaRepository;

import java.util.List;
import java.util.Optional;

public interface PublicationDao extends JpaRepository<Publication, Long>, CustomizedPublicationDao {

    Optional<List<Publication>> findByUserId(Long userId);

    List<Publication> findByUserIdOrderByCreatedAtDesc(Long userId);

    Optional<Publication> findFirstByVideoUrl(String videoUrl);

    List<Publication> findByDatasetBatchIdOrderByCreatedAtAsc(String datasetBatchId);

    // Phase 5C: Data Flywheel - find publications pending vectorization
    List<Publication> findByVectorizedFalseAndStatus(Publication.PublicationStatus status);

    List<Publication> findByVectorizedFalseAndRagEnabledTrueAndStatus(Publication.PublicationStatus status);

    List<Publication> findByStatusOrderByCreatedAtAsc(Publication.PublicationStatus status);

    List<Publication> findByStatusAndRagEnabledTrueOrderByCreatedAtAsc(Publication.PublicationStatus status);

}
