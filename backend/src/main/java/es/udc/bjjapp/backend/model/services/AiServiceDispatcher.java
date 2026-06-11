package es.udc.bjjapp.backend.model.services;

import com.fasterxml.jackson.annotation.JsonProperty;
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import es.udc.bjjapp.backend.model.entities.Publication;
import es.udc.bjjapp.backend.model.entities.PublicationDao;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.scheduling.annotation.Async;
import org.springframework.stereotype.Service;

import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

/**
 * Thin adapter responsible for the non-blocking HTTP dispatch to the Python AI microservice.
 *
 * Kept in a separate Spring bean so that @Async proxying works correctly —
 * Spring cannot intercept @Async on a method called from within the same bean.
 *
 * Uses java.net.http.HttpClient directly to guarantee the body bytes reach Python.
 * Spring RestClient sends 0 bytes in this environment regardless of converter configuration.
 */
@Service
public class AiServiceDispatcher {

    private static final Logger logger = LoggerFactory.getLogger(AiServiceDispatcher.class);

    // JDK built-in HTTP client — force HTTP/1.1 so Uvicorn never sees an h2c upgrade request
    private final HttpClient httpClient = HttpClient.newBuilder()
            .version(HttpClient.Version.HTTP_1_1)
            .build();

    @Autowired
    private PublicationDao publicationDao;

    private final ObjectMapper objectMapper = new ObjectMapper();

    @Value("${project.ai-service.url}")
    private String aiServiceBaseUrl;

    @Value("${project.ai-service.callback-url}")
    private String callbackUrl;

    // -------------------------------------------------------------------------
    // Internal DTO — fields map to Python's AnalysisRequest Pydantic model
    // -------------------------------------------------------------------------

    private static class PythonAnalysisRequest {
        @JsonProperty("publication_id")     public final String publicationId;
        @JsonProperty("video_url")          public final String videoUrl;
        @JsonProperty("clip_start_seconds") public final Double clipStartSeconds;
        @JsonProperty("clip_end_seconds")   public final Double clipEndSeconds;
        @JsonProperty("callback_url")       public final String callbackUrl;
        @JsonProperty("user_belt")          public final String userBelt = "white";
        @JsonProperty("auto_tag")           public final boolean autoTag;
        @JsonProperty("biometric_tracking") public final boolean biometricTracking;

        PythonAnalysisRequest(String publicationId, String videoUrl, String callbackUrl,
                              Double clipStartSeconds, Double clipEndSeconds,
                              boolean autoTag, boolean biometricTracking) {
            this.publicationId     = publicationId;
            this.videoUrl          = videoUrl;
            this.clipStartSeconds  = clipStartSeconds;
            this.clipEndSeconds    = clipEndSeconds;
            this.callbackUrl       = callbackUrl;
            this.autoTag           = autoTag;
            this.biometricTracking = biometricTracking;
        }
    }

    // -------------------------------------------------------------------------
    // Dispatch
    // -------------------------------------------------------------------------

    /**
     * Posts an analysis request to the Python microservice and returns immediately.
     * Python will POST results back to {@code callbackUrl} when done.
     */
    @Async("aiTaskExecutor")
    public void dispatch(Long publicationId, String videoUrl, boolean autoTag, boolean biometricTracking) {
        if (videoUrl == null
                || (!videoUrl.startsWith("http://")
                    && !videoUrl.startsWith("https://")
                    && !videoUrl.startsWith("local:"))) {
            logger.error("[AiServiceDispatcher] Aborting — video_url has unsupported scheme: '{}'", videoUrl);
            markError(publicationId);
            return;
        }

        // Serialize DTO → JSON String with explicit ObjectMapper
        String jsonBody;
        try {
            Publication publication = publicationDao.findById(publicationId).orElse(null);
            jsonBody = objectMapper.writeValueAsString(
                    new PythonAnalysisRequest(
                            String.valueOf(publicationId),
                            videoUrl,
                            callbackUrl,
                            publication != null ? publication.getClipStartSeconds() : null,
                            publication != null ? publication.getClipEndSeconds() : null,
                            autoTag,
                            biometricTracking
                    )
            );
        } catch (JsonProcessingException e) {
            logger.error("[AiServiceDispatcher] Failed to serialize request: {}", e.getMessage());
            markError(publicationId);
            return;
        }

        logger.info("[AiServiceDispatcher] Enviando a Python: " + jsonBody);

        try {
            HttpRequest request = HttpRequest.newBuilder()
                    .uri(URI.create(aiServiceBaseUrl.strip() + "/api/v1/analyze-video"))
                    .header("Content-Type", "application/json")
                    .header("Accept", "application/json")
                    .POST(HttpRequest.BodyPublishers.ofString(jsonBody))
                    .build();

            HttpResponse<String> response = httpClient.send(request, HttpResponse.BodyHandlers.ofString());

            if (response.statusCode() == 202) {
                logger.info("[AiServiceDispatcher] Python accepted analysis for publicationId={}", publicationId);
            } else {
                logger.error("[AiServiceDispatcher] Python returned HTTP {} for publicationId={}: {}",
                        response.statusCode(), publicationId, response.body());
                markError(publicationId);
            }

        } catch (IOException | InterruptedException e) {
            logger.error("[AiServiceDispatcher] Failed to dispatch to Python for publicationId={}: {}",
                    publicationId, e.getMessage(), e);
            if (e instanceof InterruptedException) {
                Thread.currentThread().interrupt();
            }
            markError(publicationId);
        }
    }

    private void markError(Long publicationId) {
        publicationDao.findById(publicationId).ifPresent(pub -> {
            pub.setStatus(Publication.PublicationStatus.ERROR);
            publicationDao.save(pub);
        });
    }
}
