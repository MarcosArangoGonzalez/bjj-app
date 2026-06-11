package es.udc.bjjapp.backend.rest.controllers;

import com.fasterxml.jackson.annotation.JsonInclude;
import com.fasterxml.jackson.annotation.JsonProperty;
import com.fasterxml.jackson.databind.ObjectMapper;
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;

import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.util.List;
import java.util.Map;

@RestController
public class RagController {

    private final HttpClient httpClient = HttpClient.newBuilder()
            .version(HttpClient.Version.HTTP_1_1)
            .build();

    private final ObjectMapper objectMapper = new ObjectMapper();

    @Value("${project.ai-service.url}")
    private String aiServiceBaseUrl;

    @Value("${project.ai-service.internal-secret}")
    private String internalSecret;

    // ── Generic proxy helper ───────────────────────────────────────────────

    private <T> T proxy(String path, Object requestBody, Class<T> responseType) {
        try {
            String reqBody = objectMapper.writeValueAsString(requestBody);
            HttpRequest request = HttpRequest.newBuilder()
                    .uri(URI.create(aiServiceBaseUrl.strip() + path))
                    .header("Content-Type", "application/json")
                    .header("Accept", "application/json")
                    .header("X-Internal-Secret", internalSecret)
                    .POST(HttpRequest.BodyPublishers.ofString(reqBody))
                    .build();

            HttpResponse<String> response = httpClient.send(request, HttpResponse.BodyHandlers.ofString());
            if (response.statusCode() >= 200 && response.statusCode() < 300) {
                return objectMapper.readValue(response.body(), responseType);
            }
            throw new ResponseStatusException(
                    HttpStatus.SERVICE_UNAVAILABLE,
                    "ai-service returned HTTP " + response.statusCode()
            );
        } catch (IOException | InterruptedException e) {
            if (e instanceof InterruptedException) Thread.currentThread().interrupt();
            throw new ResponseStatusException(HttpStatus.SERVICE_UNAVAILABLE, "Failed to call ai-service", e);
        }
    }

    // ── v1 — legacy query ──────────────────────────────────────────────────

    @PostMapping(path = "/api/v1/rag/query",
            consumes = MediaType.APPLICATION_JSON_VALUE,
            produces = MediaType.APPLICATION_JSON_VALUE)
    public ResponseEntity<RagQueryResponseDto> query(@RequestBody @Valid RagQueryRequestDto body) {
        return ResponseEntity.ok(proxy("/internal/rag/query", body, RagQueryResponseDto.class));
    }

    // ── v2 — specialized endpoints ─────────────────────────────────────────

    @PostMapping(path = "/api/v2/rag/ask",
            consumes = MediaType.APPLICATION_JSON_VALUE,
            produces = MediaType.APPLICATION_JSON_VALUE)
    public ResponseEntity<RagAskResponseDto> ask(@RequestBody @Valid RagAskRequestDto body) {
        return ResponseEntity.ok(proxy("/internal/rag/ask", body, RagAskResponseDto.class));
    }

    @PostMapping(path = "/api/v2/rag/training-plan",
            consumes = MediaType.APPLICATION_JSON_VALUE,
            produces = MediaType.APPLICATION_JSON_VALUE)
    public ResponseEntity<TrainingPlanResponseDto> trainingPlan(@RequestBody @Valid TrainingPlanRequestDto body) {
        return ResponseEntity.ok(proxy("/internal/rag/training-plan", body, TrainingPlanResponseDto.class));
    }

    @PostMapping(path = "/api/v2/rag/video-debug",
            consumes = MediaType.APPLICATION_JSON_VALUE,
            produces = MediaType.APPLICATION_JSON_VALUE)
    public ResponseEntity<VideoDebugResponseDto> videoDebug(@RequestBody @Valid VideoDebugRequestDto body) {
        return ResponseEntity.ok(proxy("/internal/rag/video-debug", body, VideoDebugResponseDto.class));
    }

    @PostMapping(path = "/api/v2/rag/reindex/{publicationId}",
            produces = MediaType.APPLICATION_JSON_VALUE)
    public ResponseEntity<Map<String, Object>> reindex(@PathVariable Long publicationId) {
        Map<String, Object> reqBody = Map.of("publication_id", publicationId, "force", true);
        @SuppressWarnings("unchecked")
        Map<String, Object> result = proxy("/internal/rag/reindex-publication", reqBody, Map.class);
        return ResponseEntity.accepted().body(result);
    }

    // ── DTOs ───────────────────────────────────────────────────────────────

    @JsonInclude(JsonInclude.Include.NON_NULL)
    public static class RagQueryFiltersDto {
        private String category;
        private String technique;

        public String getCategory() { return category; }
        public void setCategory(String category) { this.category = category; }
        public String getTechnique() { return technique; }
        public void setTechnique(String technique) { this.technique = technique; }
    }

    @JsonInclude(JsonInclude.Include.NON_NULL)
    public static class RagQueryRequestDto {
        @NotBlank
        private String query;
        private RagQueryFiltersDto filters;

        @JsonProperty("session_summary")
        private String sessionSummary;

        @JsonProperty("publication_id")
        private Integer publicationId;

        private Boolean debug;

        public String getQuery() { return query; }
        public void setQuery(String query) { this.query = query; }
        public RagQueryFiltersDto getFilters() { return filters; }
        public void setFilters(RagQueryFiltersDto filters) { this.filters = filters; }
        public String getSessionSummary() { return sessionSummary; }
        public void setSessionSummary(String sessionSummary) { this.sessionSummary = sessionSummary; }
        public Integer getPublicationId() { return publicationId; }
        public void setPublicationId(Integer publicationId) { this.publicationId = publicationId; }
        public Boolean getDebug() { return debug; }
        public void setDebug(Boolean debug) { this.debug = debug; }
    }

    @JsonInclude(JsonInclude.Include.NON_NULL)
    public static class RagSourceDto {
        @JsonProperty("knowledge_unit_id")
        private String knowledgeUnitId;

        @JsonProperty("publication_id")
        private String publicationId;

        private String title;

        @JsonProperty("source_type")
        private String sourceType;

        @JsonProperty("unit_type")
        private String unitType;

        @JsonProperty("segment_type")
        private String segmentType;

        private String technique;
        private String category;

        @JsonProperty("timestamp_start_ms")
        private Integer timestampStartMs;

        @JsonProperty("timestamp_end_ms")
        private Integer timestampEndMs;

        private Integer page;

        @JsonProperty("relevance_score")
        private Float relevanceScore;

        private Float confidence;
        private List<String> visuals;

        @JsonProperty("evidence_text")
        private String evidenceText;

        @JsonProperty("context_prev")
        private String contextPrev;

        @JsonProperty("context_next")
        private String contextNext;

        @JsonProperty("is_primary_evidence")
        private Boolean isPrimaryEvidence;

        public String getKnowledgeUnitId() { return knowledgeUnitId; }
        public void setKnowledgeUnitId(String knowledgeUnitId) { this.knowledgeUnitId = knowledgeUnitId; }
        public String getPublicationId() { return publicationId; }
        public void setPublicationId(String publicationId) { this.publicationId = publicationId; }
        public String getTitle() { return title; }
        public void setTitle(String title) { this.title = title; }
        public String getSourceType() { return sourceType; }
        public void setSourceType(String sourceType) { this.sourceType = sourceType; }
        public String getUnitType() { return unitType; }
        public void setUnitType(String unitType) { this.unitType = unitType; }
        public String getSegmentType() { return segmentType; }
        public void setSegmentType(String segmentType) { this.segmentType = segmentType; }
        public String getTechnique() { return technique; }
        public void setTechnique(String technique) { this.technique = technique; }
        public String getCategory() { return category; }
        public void setCategory(String category) { this.category = category; }
        public Integer getTimestampStartMs() { return timestampStartMs; }
        public void setTimestampStartMs(Integer timestampStartMs) { this.timestampStartMs = timestampStartMs; }
        public Integer getTimestampEndMs() { return timestampEndMs; }
        public void setTimestampEndMs(Integer timestampEndMs) { this.timestampEndMs = timestampEndMs; }
        public Integer getPage() { return page; }
        public void setPage(Integer page) { this.page = page; }
        public Float getRelevanceScore() { return relevanceScore; }
        public void setRelevanceScore(Float relevanceScore) { this.relevanceScore = relevanceScore; }
        public Float getConfidence() { return confidence; }
        public void setConfidence(Float confidence) { this.confidence = confidence; }
        public List<String> getVisuals() { return visuals; }
        public void setVisuals(List<String> visuals) { this.visuals = visuals; }
        public String getEvidenceText() { return evidenceText; }
        public void setEvidenceText(String evidenceText) { this.evidenceText = evidenceText; }
        public String getContextPrev() { return contextPrev; }
        public void setContextPrev(String contextPrev) { this.contextPrev = contextPrev; }
        public String getContextNext() { return contextNext; }
        public void setContextNext(String contextNext) { this.contextNext = contextNext; }
        public Boolean getIsPrimaryEvidence() { return isPrimaryEvidence; }
        public void setIsPrimaryEvidence(Boolean isPrimaryEvidence) { this.isPrimaryEvidence = isPrimaryEvidence; }
    }

    @JsonInclude(JsonInclude.Include.NON_NULL)
    public static class RagQueryResponseDto {
        private String answer;
        private List<RagSourceDto> sources;
        private Float confidence;
        private List<String> warnings;
        private String mode;

        @JsonProperty("session_summary")
        private String sessionSummary;

        @JsonProperty("agent_metrics")
        private Map<String, Object> agentMetrics;

        public String getAnswer() { return answer; }
        public void setAnswer(String answer) { this.answer = answer; }
        public List<RagSourceDto> getSources() { return sources; }
        public void setSources(List<RagSourceDto> sources) { this.sources = sources; }
        public Float getConfidence() { return confidence; }
        public void setConfidence(Float confidence) { this.confidence = confidence; }
        public List<String> getWarnings() { return warnings; }
        public void setWarnings(List<String> warnings) { this.warnings = warnings; }
        public String getMode() { return mode; }
        public void setMode(String mode) { this.mode = mode; }
        public String getSessionSummary() { return sessionSummary; }
        public void setSessionSummary(String sessionSummary) { this.sessionSummary = sessionSummary; }
        public Map<String, Object> getAgentMetrics() { return agentMetrics; }
        public void setAgentMetrics(Map<String, Object> agentMetrics) { this.agentMetrics = agentMetrics; }
    }

    // ── v2 DTOs ────────────────────────────────────────────────────────────

    @JsonInclude(JsonInclude.Include.NON_NULL)
    public static class RagAskRequestDto {
        @NotBlank
        private String query;
        private Map<String, String> filters;

        @JsonProperty("strict_grounding")
        private Boolean strictGrounding;

        @JsonProperty("session_id")
        private String sessionId;

        @JsonProperty("session_summary")
        private String sessionSummary;

        private Boolean debug;

        public String getQuery() { return query; }
        public void setQuery(String query) { this.query = query; }
        public Map<String, String> getFilters() { return filters; }
        public void setFilters(Map<String, String> filters) { this.filters = filters; }
        public Boolean getStrictGrounding() { return strictGrounding; }
        public void setStrictGrounding(Boolean strictGrounding) { this.strictGrounding = strictGrounding; }
        public String getSessionId() { return sessionId; }
        public void setSessionId(String sessionId) { this.sessionId = sessionId; }
        public String getSessionSummary() { return sessionSummary; }
        public void setSessionSummary(String sessionSummary) { this.sessionSummary = sessionSummary; }
        public Boolean getDebug() { return debug; }
        public void setDebug(Boolean debug) { this.debug = debug; }
    }

    @JsonInclude(JsonInclude.Include.NON_NULL)
    public static class RagAskResponseDto {
        private String answer;

        @JsonProperty("key_points")
        private List<String> keyPoints;

        private List<RagSourceDto> sources;
        private Float confidence;
        private List<String> warnings;

        @JsonProperty("insufficient_information")
        private Boolean insufficientInformation;

        private String mode;

        @JsonProperty("session_summary")
        private String sessionSummary;

        @JsonProperty("agent_metrics")
        private Map<String, Object> agentMetrics;

        public String getAnswer() { return answer; }
        public void setAnswer(String answer) { this.answer = answer; }
        public List<String> getKeyPoints() { return keyPoints; }
        public void setKeyPoints(List<String> keyPoints) { this.keyPoints = keyPoints; }
        public List<RagSourceDto> getSources() { return sources; }
        public void setSources(List<RagSourceDto> sources) { this.sources = sources; }
        public Float getConfidence() { return confidence; }
        public void setConfidence(Float confidence) { this.confidence = confidence; }
        public List<String> getWarnings() { return warnings; }
        public void setWarnings(List<String> warnings) { this.warnings = warnings; }
        public Boolean getInsufficientInformation() { return insufficientInformation; }
        public void setInsufficientInformation(Boolean v) { this.insufficientInformation = v; }
        public String getMode() { return mode; }
        public void setMode(String mode) { this.mode = mode; }
        public String getSessionSummary() { return sessionSummary; }
        public void setSessionSummary(String sessionSummary) { this.sessionSummary = sessionSummary; }
        public Map<String, Object> getAgentMetrics() { return agentMetrics; }
        public void setAgentMetrics(Map<String, Object> agentMetrics) { this.agentMetrics = agentMetrics; }
    }

    @JsonInclude(JsonInclude.Include.NON_NULL)
    public static class TrainingPlanRequestDto {
        @NotBlank
        private String goal;

        @JsonProperty("experience_level")
        private String experienceLevel;

        @JsonProperty("gi_no_gi")
        private String giNoGi;

        @JsonProperty("days_per_week")
        private Integer daysPerWeek;

        @JsonProperty("minutes_per_session")
        private Integer minutesPerSession;

        @JsonProperty("horizon_weeks")
        private Integer horizonWeeks = 6;

        @JsonProperty("competition_date")
        private String competitionDate;

        private List<String> limitations;
        private Boolean debug;

        public String getGoal() { return goal; }
        public void setGoal(String goal) { this.goal = goal; }
        public String getExperienceLevel() { return experienceLevel; }
        public void setExperienceLevel(String v) { this.experienceLevel = v; }
        public String getGiNoGi() { return giNoGi; }
        public void setGiNoGi(String v) { this.giNoGi = v; }
        public Integer getDaysPerWeek() { return daysPerWeek; }
        public void setDaysPerWeek(Integer v) { this.daysPerWeek = v; }
        public Integer getMinutesPerSession() { return minutesPerSession; }
        public void setMinutesPerSession(Integer v) { this.minutesPerSession = v; }
        public Integer getHorizonWeeks() { return horizonWeeks; }
        public void setHorizonWeeks(Integer v) { this.horizonWeeks = v; }
        public String getCompetitionDate() { return competitionDate; }
        public void setCompetitionDate(String v) { this.competitionDate = v; }
        public List<String> getLimitations() { return limitations; }
        public void setLimitations(List<String> v) { this.limitations = v; }
        public Boolean getDebug() { return debug; }
        public void setDebug(Boolean debug) { this.debug = debug; }
    }

    @JsonInclude(JsonInclude.Include.NON_NULL)
    public static class TrainingPlanResponseDto {
        private String summary;

        @JsonProperty("plan_horizon_weeks")
        private Integer planHorizonWeeks;

        private List<Map<String, Object>> sessions;

        @JsonProperty("risks_or_gaps")
        private List<String> risksOrGaps;

        private List<RagSourceDto> sources;
        private Float confidence;
        private List<String> warnings;
        private String mode;

        @JsonProperty("agent_metrics")
        private Map<String, Object> agentMetrics;

        public String getSummary() { return summary; }
        public void setSummary(String v) { this.summary = v; }
        public Integer getPlanHorizonWeeks() { return planHorizonWeeks; }
        public void setPlanHorizonWeeks(Integer v) { this.planHorizonWeeks = v; }
        public List<Map<String, Object>> getSessions() { return sessions; }
        public void setSessions(List<Map<String, Object>> v) { this.sessions = v; }
        public List<String> getRisksOrGaps() { return risksOrGaps; }
        public void setRisksOrGaps(List<String> v) { this.risksOrGaps = v; }
        public List<RagSourceDto> getSources() { return sources; }
        public void setSources(List<RagSourceDto> v) { this.sources = v; }
        public Float getConfidence() { return confidence; }
        public void setConfidence(Float v) { this.confidence = v; }
        public List<String> getWarnings() { return warnings; }
        public void setWarnings(List<String> v) { this.warnings = v; }
        public String getMode() { return mode; }
        public void setMode(String v) { this.mode = v; }
        public Map<String, Object> getAgentMetrics() { return agentMetrics; }
        public void setAgentMetrics(Map<String, Object> v) { this.agentMetrics = v; }
    }

    @JsonInclude(JsonInclude.Include.NON_NULL)
    public static class VideoDebugRequestDto {
        @JsonProperty("publication_id")
        private Long publicationId;

        private String query;

        @JsonProperty("focus_technique")
        private String focusTechnique;

        @JsonProperty("strict_grounding")
        private Boolean strictGrounding = true;

        @JsonProperty("include_reference_sources")
        private Boolean includeReferenceSources = true;

        private Boolean debug;

        public Long getPublicationId() { return publicationId; }
        public void setPublicationId(Long v) { this.publicationId = v; }
        public String getQuery() { return query; }
        public void setQuery(String v) { this.query = v; }
        public String getFocusTechnique() { return focusTechnique; }
        public void setFocusTechnique(String v) { this.focusTechnique = v; }
        public Boolean getStrictGrounding() { return strictGrounding; }
        public void setStrictGrounding(Boolean v) { this.strictGrounding = v; }
        public Boolean getIncludeReferenceSources() { return includeReferenceSources; }
        public void setIncludeReferenceSources(Boolean v) { this.includeReferenceSources = v; }
        public Boolean getDebug() { return debug; }
        public void setDebug(Boolean v) { this.debug = v; }
    }

    @JsonInclude(JsonInclude.Include.NON_NULL)
    public static class VideoDebugResponseDto {
        private String summary;

        @JsonProperty("timeline_feedback")
        private List<Map<String, Object>> timelineFeedback;

        @JsonProperty("top_corrections")
        private List<String> topCorrections;

        @JsonProperty("follow_up_drills")
        private List<String> followUpDrills;

        private List<RagSourceDto> sources;
        private Float confidence;
        private List<String> warnings;
        private String mode;

        @JsonProperty("agent_metrics")
        private Map<String, Object> agentMetrics;

        public String getSummary() { return summary; }
        public void setSummary(String v) { this.summary = v; }
        public List<Map<String, Object>> getTimelineFeedback() { return timelineFeedback; }
        public void setTimelineFeedback(List<Map<String, Object>> v) { this.timelineFeedback = v; }
        public List<String> getTopCorrections() { return topCorrections; }
        public void setTopCorrections(List<String> v) { this.topCorrections = v; }
        public List<String> getFollowUpDrills() { return followUpDrills; }
        public void setFollowUpDrills(List<String> v) { this.followUpDrills = v; }
        public List<RagSourceDto> getSources() { return sources; }
        public void setSources(List<RagSourceDto> v) { this.sources = v; }
        public Float getConfidence() { return confidence; }
        public void setConfidence(Float v) { this.confidence = v; }
        public List<String> getWarnings() { return warnings; }
        public void setWarnings(List<String> v) { this.warnings = v; }
        public String getMode() { return mode; }
        public void setMode(String v) { this.mode = v; }
        public Map<String, Object> getAgentMetrics() { return agentMetrics; }
        public void setAgentMetrics(Map<String, Object> v) { this.agentMetrics = v; }
    }
}
