package es.udc.bjjapp.backend.model.entities;

import org.springframework.data.jpa.repository.JpaRepository;

import java.util.List;
import java.util.Optional;

public interface DatasetProcessingCheckpointDao extends JpaRepository<DatasetProcessingCheckpoint, Long> {

    Optional<DatasetProcessingCheckpoint> findByBatchIdAndPublication_Id(String batchId, Long publicationId);

    List<DatasetProcessingCheckpoint> findByBatchIdOrderByCreatedAtAsc(String batchId);

    List<DatasetProcessingCheckpoint> findByBatchIdAndStatusOrderByCreatedAtAsc(
            String batchId,
            DatasetProcessingCheckpoint.Status status);
}
