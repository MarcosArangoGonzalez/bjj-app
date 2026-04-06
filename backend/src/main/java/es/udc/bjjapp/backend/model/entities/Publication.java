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

    @Column(name = "primary_detected_class", length = 60)
    private String primaryDetectedClass;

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

    public String getPrimaryDetectedClass() {
        return primaryDetectedClass;
    }

    public void setPrimaryDetectedClass(String primaryDetectedClass) {
        this.primaryDetectedClass = primaryDetectedClass;
    }

    public List<Map<String, Object>> getCombatStory() {
        return combatStory;
    }

    public void setCombatStory(List<Map<String, Object>> combatStory) {
        this.combatStory = combatStory;
    }
}
