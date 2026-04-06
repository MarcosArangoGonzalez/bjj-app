package es.udc.bjjapp.backend.rest.dtos;

import com.fasterxml.jackson.annotation.JsonProperty;
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import java.util.Map;
import java.util.List;

/**
 * Payload received from the Python AI microservice via the webhook callback.
 * Python POSTs this to /api/v1/analysis/webhook after completing background processing.
 */
public class PythonCallbackDto {

    @NotNull
    @JsonProperty("publication_id")
    private Long publicationId;

    /** "completed" or "error" */
    @NotBlank
    private String status;

    @Valid
    private List<DetectedFrameDto> frames;

    @JsonProperty("combat_story")
    private List<Map<String, Object>> combatStory;

    @JsonProperty("error_message")
    private String errorMessage;

    @JsonProperty("primary_detected_class")
    private String primaryDetectedClass;

    public PythonCallbackDto() {}

    public Long getPublicationId() { return publicationId; }
    public void setPublicationId(Long publicationId) { this.publicationId = publicationId; }

    public String getStatus() { return status; }
    public void setStatus(String status) { this.status = status; }

    public List<DetectedFrameDto> getFrames() { return frames; }
    public void setFrames(List<DetectedFrameDto> frames) { this.frames = frames; }

    public String getErrorMessage() { return errorMessage; }
    public void setErrorMessage(String errorMessage) { this.errorMessage = errorMessage; }

    public List<Map<String, Object>> getCombatStory() { return combatStory; }
    public void setCombatStory(List<Map<String, Object>> combatStory) { this.combatStory = combatStory; }

    public String getPrimaryDetectedClass() { return primaryDetectedClass; }
    public void setPrimaryDetectedClass(String primaryDetectedClass) { this.primaryDetectedClass = primaryDetectedClass; }
}
