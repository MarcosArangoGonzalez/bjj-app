package es.udc.bjjapp.backend.rest.dtos;

import com.fasterxml.jackson.annotation.JsonProperty;
import java.time.LocalDateTime;

public class AnnotationDto {

    private Long id;
    private Integer frameIndex;
    private Double timestampSeconds;
    private String detectedClass;
    private Double confidence;
    private String jointAngles;
    private String feedback;
    @JsonProperty("suggested_tags")
    private String suggestedTags;

    @JsonProperty("player_role")
    private String playerRole;
    private LocalDateTime createdAt;

    public AnnotationDto() {}

    public Long getId() { return id; }
    public void setId(Long id) { this.id = id; }

    public Integer getFrameIndex() { return frameIndex; }
    public void setFrameIndex(Integer frameIndex) { this.frameIndex = frameIndex; }

    public Double getTimestampSeconds() { return timestampSeconds; }
    public void setTimestampSeconds(Double timestampSeconds) { this.timestampSeconds = timestampSeconds; }

    public String getDetectedClass() { return detectedClass; }
    public void setDetectedClass(String detectedClass) { this.detectedClass = detectedClass; }

    public Double getConfidence() { return confidence; }
    public void setConfidence(Double confidence) { this.confidence = confidence; }

    public String getJointAngles() { return jointAngles; }
    public void setJointAngles(String jointAngles) { this.jointAngles = jointAngles; }

    public String getFeedback() { return feedback; }
    public void setFeedback(String feedback) { this.feedback = feedback; }

    public String getSuggestedTags() { return suggestedTags; }
    public void setSuggestedTags(String suggestedTags) { this.suggestedTags = suggestedTags; }

    public String getPlayerRole() { return playerRole; }
    public void setPlayerRole(String playerRole) { this.playerRole = playerRole; }

    public LocalDateTime getCreatedAt() { return createdAt; }
    public void setCreatedAt(LocalDateTime createdAt) { this.createdAt = createdAt; }
}
