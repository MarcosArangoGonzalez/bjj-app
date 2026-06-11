package es.udc.bjjapp.backend.model.entities;

import jakarta.persistence.*;
import org.hibernate.annotations.CreationTimestamp;
import org.hibernate.annotations.JdbcTypeCode;
import org.hibernate.annotations.UpdateTimestamp;
import org.hibernate.type.SqlTypes;

import java.time.LocalDateTime;
import java.util.Map;

@Entity
@Table(name = "knowledge_unit")
public class KnowledgeUnit {

    public enum UnitType {
        PUBLICATION_SUMMARY,
        VIDEO_SEGMENT
    }

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "knowledge_unit_id", nullable = false, unique = true, length = 180)
    private String knowledgeUnitId;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "publicationid", nullable = false)
    private Publication publication;

    @Enumerated(EnumType.STRING)
    @Column(name = "unit_type", nullable = false, length = 40)
    private UnitType unitType;

    @Column(name = "source_type", length = 40)
    private String sourceType;

    @Column(name = "content", nullable = false, columnDefinition = "TEXT")
    private String content;

    @JdbcTypeCode(SqlTypes.JSON)
    @Column(name = "metadata", columnDefinition = "jsonb")
    private Map<String, Object> metadata;

    @Column(name = "embedding_version", nullable = false, length = 80)
    private String embeddingVersion;

    @Column(name = "metadata_version", nullable = false, length = 40)
    private String metadataVersion;

    @CreationTimestamp
    @Column(name = "createdat", nullable = false, updatable = false)
    private LocalDateTime createdAt;

    @UpdateTimestamp
    @Column(name = "updatedat", nullable = false)
    private LocalDateTime updatedAt;

    public KnowledgeUnit() {
    }

    public KnowledgeUnit(String knowledgeUnitId, Publication publication, UnitType unitType,
            String sourceType, String content, Map<String, Object> metadata,
            String embeddingVersion, String metadataVersion) {
        this.knowledgeUnitId = knowledgeUnitId;
        this.publication = publication;
        this.unitType = unitType;
        this.sourceType = sourceType;
        this.content = content;
        this.metadata = metadata;
        this.embeddingVersion = embeddingVersion;
        this.metadataVersion = metadataVersion;
    }

    public Long getId() { return id; }
    public void setId(Long id) { this.id = id; }

    public String getKnowledgeUnitId() { return knowledgeUnitId; }
    public void setKnowledgeUnitId(String knowledgeUnitId) { this.knowledgeUnitId = knowledgeUnitId; }

    public Publication getPublication() { return publication; }
    public void setPublication(Publication publication) { this.publication = publication; }

    public UnitType getUnitType() { return unitType; }
    public void setUnitType(UnitType unitType) { this.unitType = unitType; }

    public String getSourceType() { return sourceType; }
    public void setSourceType(String sourceType) { this.sourceType = sourceType; }

    public String getContent() { return content; }
    public void setContent(String content) { this.content = content; }

    public Map<String, Object> getMetadata() { return metadata; }
    public void setMetadata(Map<String, Object> metadata) { this.metadata = metadata; }

    public String getEmbeddingVersion() { return embeddingVersion; }
    public void setEmbeddingVersion(String embeddingVersion) { this.embeddingVersion = embeddingVersion; }

    public String getMetadataVersion() { return metadataVersion; }
    public void setMetadataVersion(String metadataVersion) { this.metadataVersion = metadataVersion; }

    public LocalDateTime getCreatedAt() { return createdAt; }
    public void setCreatedAt(LocalDateTime createdAt) { this.createdAt = createdAt; }

    public LocalDateTime getUpdatedAt() { return updatedAt; }
    public void setUpdatedAt(LocalDateTime updatedAt) { this.updatedAt = updatedAt; }
}
