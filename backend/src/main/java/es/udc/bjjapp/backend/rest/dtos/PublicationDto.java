package es.udc.bjjapp.backend.rest.dtos;

import es.udc.bjjapp.backend.model.entities.Publication.PublicationStatus;

import java.time.LocalDateTime;
import java.util.List;
import java.util.Map;

public class PublicationDto {

    private Long id;
    private String title;
    private String description;
    private String videoUrl;
    private String sourceType;
    private PublicationStatus status;
    private boolean published;
    private String primaryDetectedClass;
    private String practiceType;
    private List<String> practiceTypes;
    private List<String> tags;
    private List<Map<String, Object>> combatStory;
    private String primaryTechnique;
    private String primaryPosition;
    private String language;
    private List<String> athletes;
    private String instructor;
    private String eventName;
    private String academy;
    private String levelTarget;
    private String curatorName;
    private LocalDateTime curatedAt;
    private boolean curated;
    private Map<String, Object> metadataConfidence;
    private String authorName;
    private Long authorId;
    private LocalDateTime createdAt;
    private LocalDateTime updatedAt;

    public PublicationDto() {}

    public Long getId() { return id; }
    public void setId(Long id) { this.id = id; }

    public String getTitle() { return title; }
    public void setTitle(String title) { this.title = title; }

    public String getDescription() { return description; }
    public void setDescription(String description) { this.description = description; }

    public String getVideoUrl() { return videoUrl; }
    public void setVideoUrl(String videoUrl) { this.videoUrl = videoUrl; }

    public String getSourceType() { return sourceType; }
    public void setSourceType(String sourceType) { this.sourceType = sourceType; }

    public PublicationStatus getStatus() { return status; }
    public void setStatus(PublicationStatus status) { this.status = status; }

    public boolean isPublished() { return published; }
    public void setPublished(boolean published) { this.published = published; }

    public String getPrimaryDetectedClass() { return primaryDetectedClass; }
    public void setPrimaryDetectedClass(String primaryDetectedClass) { this.primaryDetectedClass = primaryDetectedClass; }

    public String getPracticeType() { return practiceType; }
    public void setPracticeType(String practiceType) { this.practiceType = practiceType; }

    public List<String> getPracticeTypes() { return practiceTypes; }
    public void setPracticeTypes(List<String> practiceTypes) { this.practiceTypes = practiceTypes; }

    public List<String> getTags() { return tags; }
    public void setTags(List<String> tags) { this.tags = tags; }

    public List<Map<String, Object>> getCombatStory() { return combatStory; }
    public void setCombatStory(List<Map<String, Object>> combatStory) { this.combatStory = combatStory; }

    public String getPrimaryTechnique() { return primaryTechnique; }
    public void setPrimaryTechnique(String primaryTechnique) { this.primaryTechnique = primaryTechnique; }

    public String getPrimaryPosition() { return primaryPosition; }
    public void setPrimaryPosition(String primaryPosition) { this.primaryPosition = primaryPosition; }

    public String getLanguage() { return language; }
    public void setLanguage(String language) { this.language = language; }

    public List<String> getAthletes() { return athletes; }
    public void setAthletes(List<String> athletes) { this.athletes = athletes; }

    public String getInstructor() { return instructor; }
    public void setInstructor(String instructor) { this.instructor = instructor; }

    public String getEventName() { return eventName; }
    public void setEventName(String eventName) { this.eventName = eventName; }

    public String getAcademy() { return academy; }
    public void setAcademy(String academy) { this.academy = academy; }

    public String getLevelTarget() { return levelTarget; }
    public void setLevelTarget(String levelTarget) { this.levelTarget = levelTarget; }

    public String getCuratorName() { return curatorName; }
    public void setCuratorName(String curatorName) { this.curatorName = curatorName; }

    public LocalDateTime getCuratedAt() { return curatedAt; }
    public void setCuratedAt(LocalDateTime curatedAt) { this.curatedAt = curatedAt; }

    public boolean isCurated() { return curated; }
    public void setCurated(boolean curated) { this.curated = curated; }

    public Map<String, Object> getMetadataConfidence() { return metadataConfidence; }
    public void setMetadataConfidence(Map<String, Object> metadataConfidence) { this.metadataConfidence = metadataConfidence; }

    public String getAuthorName() { return authorName; }
    public void setAuthorName(String authorName) { this.authorName = authorName; }

    public Long getAuthorId() { return authorId; }
    public void setAuthorId(Long authorId) { this.authorId = authorId; }

    public LocalDateTime getCreatedAt() { return createdAt; }
    public void setCreatedAt(LocalDateTime createdAt) { this.createdAt = createdAt; }

    public LocalDateTime getUpdatedAt() { return updatedAt; }
    public void setUpdatedAt(LocalDateTime updatedAt) { this.updatedAt = updatedAt; }
}
