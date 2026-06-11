package es.udc.bjjapp.backend.model.entities;

import jakarta.persistence.*;
import org.hibernate.annotations.CreationTimestamp;
import org.hibernate.annotations.UpdateTimestamp;
import org.hibernate.type.SqlTypes;
import org.hibernate.annotations.JdbcTypeCode;
import java.time.LocalDateTime;
import java.util.HashSet;
import java.util.Set;
import java.util.List;
import java.util.Map;

@Entity
@Table(name = "publication")
public class Publication {

    public enum PublicationStatus {
        UPLOADED,
        PROCESSING,
        COMPLETED,
        ERROR
    }

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "title", nullable = false, length = 60)
    private String title;

    @Column(name = "description", nullable = false, columnDefinition = "TEXT")
    private String description;

    @Column(name = "videourl", nullable = false)
    private String videoUrl;

    @Column(name = "sourcetype", length = 20)
    private String sourceType;

    @Enumerated(EnumType.STRING)
    @Column(name = "status", nullable = false)
    private PublicationStatus status = PublicationStatus.PROCESSING;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "userid", nullable = false)
    private User user;

    @ManyToMany(fetch = FetchType.LAZY, cascade = { CascadeType.PERSIST, CascadeType.MERGE })
    @JoinTable(name = "publicationtag", joinColumns = @JoinColumn(name = "publicationid"), inverseJoinColumns = @JoinColumn(name = "tagid"))
    private Set<Tag> tags = new HashSet<>();

    // Stored as a float array; actual vector operations happen at the DB layer via
    // pgvector.
    @Column(columnDefinition = "vector(384)")
    private float[] embedding;

    @Column(name = "published", nullable = false)
    private boolean published = false;

    // Phase 5C: Data Flywheel support
    @Column(name = "vectorized", nullable = false)
    private boolean vectorized = false;

    @Column(name = "knowledge_units_created", nullable = false)
    private boolean knowledgeUnitsCreated = false;

    @Column(name = "rag_reviewed", nullable = false)
    private boolean ragReviewed = false;

    @Column(name = "rag_enabled", nullable = false)
    private boolean ragEnabled = false;

    @Column(name = "rag_reviewed_by")
    private Long ragReviewedBy;

    @Column(name = "rag_reviewed_at")
    private LocalDateTime ragReviewedAt;

    @Column(name = "primary_detected_class", length = 60)
    private String primaryDetectedClass;

    @Column(name = "primary_technique", length = 80)
    private String primaryTechnique;

    @Column(name = "primary_position", length = 80)
    private String primaryPosition;

    @Column(name = "language", length = 20)
    private String language;

    @JdbcTypeCode(SqlTypes.JSON)
    @Column(name = "athletes", columnDefinition = "jsonb")
    private List<String> athletes;

    @Column(name = "instructor", length = 120)
    private String instructor;

    @Column(name = "event_name", length = 160)
    private String eventName;

    @Column(name = "academy", length = 160)
    private String academy;

    @Column(name = "level_target", length = 30)
    private String levelTarget;

    @Column(name = "curator_name", length = 120)
    private String curatorName;

    @Column(name = "curated_at")
    private LocalDateTime curatedAt;

    @Column(name = "curated", nullable = false)
    private boolean curated = false;

    @Column(name = "canonical_dataset", nullable = false)
    private boolean canonicalDataset = false;

    @Column(name = "dataset_batch_id", length = 120)
    private String datasetBatchId;

    @Column(name = "tree_id", length = 160)
    private String treeId;

    @Column(name = "tree_name", length = 180)
    private String treeName;

    @Column(name = "tree_type", length = 60)
    private String treeType;

    @Column(name = "tree_subtype", length = 80)
    private String treeSubtype;

    @JdbcTypeCode(SqlTypes.JSON)
    @Column(name = "tree_path_names", columnDefinition = "jsonb")
    private List<String> treePathNames;

    @Column(name = "clip_start_seconds")
    private Double clipStartSeconds;

    @Column(name = "clip_end_seconds")
    private Double clipEndSeconds;

    @JdbcTypeCode(SqlTypes.JSON)
    @Column(name = "metadata_confidence", columnDefinition = "jsonb")
    private Map<String, Object> metadataConfidence;

    @CreationTimestamp
    @Column(name = "createdat", nullable = false, updatable = false)
    private LocalDateTime createdAt;

    @UpdateTimestamp
    @Column(name = "updatedat", nullable = false)
    private LocalDateTime updatedAt;

    @JdbcTypeCode(SqlTypes.JSON)
    @Column(name = "combat_story", columnDefinition = "jsonb")
    private List<Map<String, Object>> combatStory;
 
    public Publication() {
    }

    public Publication(String title, String description, String videoUrl, PublicationStatus status, User user) {
        this.title = title;
        this.description = description;
        this.videoUrl = videoUrl;
        this.status = status;
        this.user = user;
    }

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getTitle() {
        return title;
    }

    public void setTitle(String title) {
        this.title = title;
    }

    public String getDescription() {
        return description;
    }

    public void setDescription(String description) {
        this.description = description;
    }

    public String getVideoUrl() {
        return videoUrl;
    }

    public void setVideoUrl(String videoUrl) {
        this.videoUrl = videoUrl;
    }

    public String getSourceType() {
        return sourceType;
    }

    public void setSourceType(String sourceType) {
        this.sourceType = sourceType;
    }

    public PublicationStatus getStatus() {
        return status;
    }

    public void setStatus(PublicationStatus status) {
        this.status = status;
    }

    public User getUser() {
        return user;
    }

    public void setUser(User user) {
        this.user = user;
    }

    public Set<Tag> getTags() {
        return tags;
    }

    public void setTags(Set<Tag> tags) {
        this.tags = tags;
    }

    public void addTag(Tag tag) {
        tags.add(tag);
    }

    public void removeTag(Tag tag) {
        tags.remove(tag);
    }

    public float[] getEmbedding() {
        return embedding;
    }

    public void setEmbedding(float[] embedding) {
        this.embedding = embedding;
    }

    public LocalDateTime getCreatedAt() {
        return createdAt;
    }

    public void setCreatedAt(LocalDateTime createdAt) {
        this.createdAt = createdAt;
    }

    public LocalDateTime getUpdatedAt() {
        return updatedAt;
    }

    public void setUpdatedAt(LocalDateTime updatedAt) {
        this.updatedAt = updatedAt;
    }

    public boolean isPublished() {
        return published;
    }

    public void setPublished(boolean published) {
        this.published = published;
    }

    public boolean isVectorized() {
        return vectorized;
    }

    public void setVectorized(boolean vectorized) {
        this.vectorized = vectorized;
    }

    public boolean isKnowledgeUnitsCreated() {
        return knowledgeUnitsCreated;
    }

    public void setKnowledgeUnitsCreated(boolean knowledgeUnitsCreated) {
        this.knowledgeUnitsCreated = knowledgeUnitsCreated;
    }

    public boolean isRagReviewed() {
        return ragReviewed;
    }

    public void setRagReviewed(boolean ragReviewed) {
        this.ragReviewed = ragReviewed;
    }

    public boolean isRagEnabled() {
        return ragEnabled;
    }

    public void setRagEnabled(boolean ragEnabled) {
        this.ragEnabled = ragEnabled;
    }

    public Long getRagReviewedBy() {
        return ragReviewedBy;
    }

    public void setRagReviewedBy(Long ragReviewedBy) {
        this.ragReviewedBy = ragReviewedBy;
    }

    public LocalDateTime getRagReviewedAt() {
        return ragReviewedAt;
    }

    public void setRagReviewedAt(LocalDateTime ragReviewedAt) {
        this.ragReviewedAt = ragReviewedAt;
    }

    public String getPrimaryDetectedClass() {
        return primaryDetectedClass;
    }

    public void setPrimaryDetectedClass(String primaryDetectedClass) {
        this.primaryDetectedClass = primaryDetectedClass;
    }

    public String getPrimaryTechnique() {
        return primaryTechnique;
    }

    public void setPrimaryTechnique(String primaryTechnique) {
        this.primaryTechnique = primaryTechnique;
    }

    public String getPrimaryPosition() {
        return primaryPosition;
    }

    public void setPrimaryPosition(String primaryPosition) {
        this.primaryPosition = primaryPosition;
    }

    public String getLanguage() {
        return language;
    }

    public void setLanguage(String language) {
        this.language = language;
    }

    public List<String> getAthletes() {
        return athletes;
    }

    public void setAthletes(List<String> athletes) {
        this.athletes = athletes;
    }

    public String getInstructor() {
        return instructor;
    }

    public void setInstructor(String instructor) {
        this.instructor = instructor;
    }

    public String getEventName() {
        return eventName;
    }

    public void setEventName(String eventName) {
        this.eventName = eventName;
    }

    public String getAcademy() {
        return academy;
    }

    public void setAcademy(String academy) {
        this.academy = academy;
    }

    public String getLevelTarget() {
        return levelTarget;
    }

    public void setLevelTarget(String levelTarget) {
        this.levelTarget = levelTarget;
    }

    public String getCuratorName() {
        return curatorName;
    }

    public void setCuratorName(String curatorName) {
        this.curatorName = curatorName;
    }

    public LocalDateTime getCuratedAt() {
        return curatedAt;
    }

    public void setCuratedAt(LocalDateTime curatedAt) {
        this.curatedAt = curatedAt;
    }

    public boolean isCurated() {
        return curated;
    }

    public void setCurated(boolean curated) {
        this.curated = curated;
    }

    public boolean isCanonicalDataset() {
        return canonicalDataset;
    }

    public void setCanonicalDataset(boolean canonicalDataset) {
        this.canonicalDataset = canonicalDataset;
    }

    public String getDatasetBatchId() {
        return datasetBatchId;
    }

    public void setDatasetBatchId(String datasetBatchId) {
        this.datasetBatchId = datasetBatchId;
    }

    public String getTreeId() {
        return treeId;
    }

    public void setTreeId(String treeId) {
        this.treeId = treeId;
    }

    public String getTreeName() {
        return treeName;
    }

    public void setTreeName(String treeName) {
        this.treeName = treeName;
    }

    public String getTreeType() {
        return treeType;
    }

    public void setTreeType(String treeType) {
        this.treeType = treeType;
    }

    public String getTreeSubtype() {
        return treeSubtype;
    }

    public void setTreeSubtype(String treeSubtype) {
        this.treeSubtype = treeSubtype;
    }

    public List<String> getTreePathNames() {
        return treePathNames;
    }

    public void setTreePathNames(List<String> treePathNames) {
        this.treePathNames = treePathNames;
    }

    public Double getClipStartSeconds() {
        return clipStartSeconds;
    }

    public void setClipStartSeconds(Double clipStartSeconds) {
        this.clipStartSeconds = clipStartSeconds;
    }

    public Double getClipEndSeconds() {
        return clipEndSeconds;
    }

    public void setClipEndSeconds(Double clipEndSeconds) {
        this.clipEndSeconds = clipEndSeconds;
    }

    public Map<String, Object> getMetadataConfidence() {
        return metadataConfidence;
    }

    public void setMetadataConfidence(Map<String, Object> metadataConfidence) {
        this.metadataConfidence = metadataConfidence;
    }

    public List<Map<String, Object>> getCombatStory() {
        return combatStory;
    }

    public void setCombatStory(List<Map<String, Object>> combatStory) {
        this.combatStory = combatStory;
    }
}
