package es.udc.bjjapp.backend.model.entities;

import jakarta.persistence.*;
import org.hibernate.annotations.CreationTimestamp;
import org.hibernate.annotations.JdbcTypeCode;
import org.hibernate.annotations.UpdateTimestamp;
import org.hibernate.type.SqlTypes;

import java.time.Instant;
import java.util.Map;

@Entity
@Table(name = "dataset_processing_checkpoint",
        uniqueConstraints = @UniqueConstraint(name = "DatasetCheckpointBatchPublicationUnique",
                columnNames = {"batch_id", "publication_id"}),
        indexes = {
                @Index(name = "DatasetCheckpointBatchStatusIndex", columnList = "batch_id,status"),
                @Index(name = "DatasetCheckpointPublicationIndex", columnList = "publication_id")
        })
public class DatasetProcessingCheckpoint {

    public enum Status { queued, running, completed, failed, skipped, needs_review }

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "batch_id", nullable = false, length = 120)
    private String batchId;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "publication_id", nullable = false)
    private Publication publication;

    @Column(name = "tree_id", length = 160)
    private String treeId;

    @Enumerated(EnumType.STRING)
    @Column(name = "status", nullable = false, length = 30)
    private Status status = Status.queued;

    @Column(name = "attempts", nullable = false)
    private int attempts = 0;

    @Column(name = "last_error", columnDefinition = "TEXT")
    private String lastError;

    @Column(name = "started_at")
    private Instant startedAt;

    @Column(name = "finished_at")
    private Instant finishedAt;

    @JdbcTypeCode(SqlTypes.JSON)
    @Column(name = "checkpoint_payload", columnDefinition = "jsonb")
    private Map<String, Object> checkpointPayload;

    @CreationTimestamp
    @Column(name = "created_at", nullable = false, updatable = false)
    private Instant createdAt;

    @UpdateTimestamp
    @Column(name = "updated_at", nullable = false)
    private Instant updatedAt;

    public DatasetProcessingCheckpoint() {}

    public DatasetProcessingCheckpoint(String batchId, Publication publication, String treeId) {
        this.batchId = batchId;
        this.publication = publication;
        this.treeId = treeId;
    }

    public Long getId() { return id; }
    public String getBatchId() { return batchId; }
    public void setBatchId(String batchId) { this.batchId = batchId; }
    public Publication getPublication() { return publication; }
    public void setPublication(Publication publication) { this.publication = publication; }
    public String getTreeId() { return treeId; }
    public void setTreeId(String treeId) { this.treeId = treeId; }
    public Status getStatus() { return status; }
    public void setStatus(Status status) { this.status = status; }
    public int getAttempts() { return attempts; }
    public void setAttempts(int attempts) { this.attempts = attempts; }
    public String getLastError() { return lastError; }
    public void setLastError(String lastError) { this.lastError = lastError; }
    public Instant getStartedAt() { return startedAt; }
    public void setStartedAt(Instant startedAt) { this.startedAt = startedAt; }
    public Instant getFinishedAt() { return finishedAt; }
    public void setFinishedAt(Instant finishedAt) { this.finishedAt = finishedAt; }
    public Map<String, Object> getCheckpointPayload() { return checkpointPayload; }
    public void setCheckpointPayload(Map<String, Object> checkpointPayload) { this.checkpointPayload = checkpointPayload; }
    public Instant getCreatedAt() { return createdAt; }
    public Instant getUpdatedAt() { return updatedAt; }
}
