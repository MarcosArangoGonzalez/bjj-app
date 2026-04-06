package es.udc.bjjapp.backend.rest.dtos;

import com.fasterxml.jackson.annotation.JsonProperty;

/**
 * Payload sent to the Python AI microservice to trigger video analysis.
 * Maps to the FastAPI AnalysisRequest Pydantic model (snake_case fields).
 */
public class PythonAnalysisRequestDto {

    @JsonProperty("publication_id")
    private String publicationId;

    @JsonProperty("video_url")
    private String videoUrl;

    @JsonProperty("callback_url")
    private String callbackUrl;

    @JsonProperty("user_belt")
    private String userBelt = "white";

    @JsonProperty("auto_tag")
    private boolean autoTag = true;

    @JsonProperty("biometric_tracking")
    private boolean biometricTracking = false;

    public PythonAnalysisRequestDto() {}

    public PythonAnalysisRequestDto(String publicationId, String videoUrl, String callbackUrl,
                                    boolean autoTag, boolean biometricTracking) {
        this.publicationId = publicationId;
        this.videoUrl = videoUrl;
        this.callbackUrl = callbackUrl;
        this.autoTag = autoTag;
        this.biometricTracking = biometricTracking;
    }

    public String getPublicationId() { return publicationId; }
    public void setPublicationId(String publicationId) { this.publicationId = publicationId; }

    public String getVideoUrl() { return videoUrl; }
    public void setVideoUrl(String videoUrl) { this.videoUrl = videoUrl; }

    public String getCallbackUrl() { return callbackUrl; }
    public void setCallbackUrl(String callbackUrl) { this.callbackUrl = callbackUrl; }

    public String getUserBelt() { return userBelt; }
    public void setUserBelt(String userBelt) { this.userBelt = userBelt; }

    public boolean isAutoTag() { return autoTag; }
    public void setAutoTag(boolean autoTag) { this.autoTag = autoTag; }

    public boolean isBiometricTracking() { return biometricTracking; }
    public void setBiometricTracking(boolean biometricTracking) { this.biometricTracking = biometricTracking; }
}
