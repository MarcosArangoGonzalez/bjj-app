package es.udc.bjjapp.backend.rest.controllers;

import es.udc.bjjapp.backend.model.entities.DatasetProcessingCheckpoint;
import es.udc.bjjapp.backend.model.entities.DatasetProcessingCheckpointDao;
import es.udc.bjjapp.backend.model.entities.Publication;
import es.udc.bjjapp.backend.model.entities.PublicationDao;
import es.udc.bjjapp.backend.model.entities.User;
import es.udc.bjjapp.backend.model.entities.UserDao;
import es.udc.bjjapp.backend.model.services.PublicationService;
import es.udc.bjjapp.backend.model.services.AnalysisOrchestratorService;
import jakarta.transaction.Transactional;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;

import java.time.Instant;
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

@RestController
@RequestMapping("/api/v1/internal/dataset-checkpoints")
public class InternalDatasetCheckpointController {

    @Value("${project.ai-service.internal-secret}")
    private String internalSecret;

    @Autowired
    private DatasetProcessingCheckpointDao checkpointDao;

    @Autowired
    private PublicationDao publicationDao;

    @Autowired
    private UserDao userDao;

    @Autowired
    private PublicationService publicationService;

    @Autowired
    private AnalysisOrchestratorService analysisOrchestratorService;

    @GetMapping
    public List<Map<String, Object>> list(
            @RequestHeader("X-Internal-Secret") String secret,
            @RequestParam String batchId) {
        checkSecret(secret);
        return checkpointDao.findByBatchIdOrderByCreatedAtAsc(batchId)
                .stream()
                .map(this::toDto)
                .collect(Collectors.toList());
    }

    @PutMapping
    @Transactional
    public Map<String, Object> upsert(
            @RequestHeader("X-Internal-Secret") String secret,
            @RequestBody Map<String, Object> body) {
        checkSecret(secret);

        String batchId = requiredString(body, "batchId");
        Long publicationId = Long.valueOf(String.valueOf(body.get("publicationId")));
        Publication publication = publicationDao.findById(publicationId)
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "Publication not found"));

        DatasetProcessingCheckpoint checkpoint = checkpointDao
                .findByBatchIdAndPublication_Id(batchId, publicationId)
                .orElseGet(() -> new DatasetProcessingCheckpoint(batchId, publication, publication.getTreeId()));

        checkpoint.setTreeId(stringValue(body.get("treeId"), publication.getTreeId()));
        if (body.get("status") != null) {
            DatasetProcessingCheckpoint.Status status = DatasetProcessingCheckpoint.Status.valueOf(String.valueOf(body.get("status")));
            checkpoint.setStatus(status);
            if (status == DatasetProcessingCheckpoint.Status.running && checkpoint.getStartedAt() == null) {
                checkpoint.setStartedAt(Instant.now());
            }
            if (status == DatasetProcessingCheckpoint.Status.completed
                    || status == DatasetProcessingCheckpoint.Status.failed
                    || status == DatasetProcessingCheckpoint.Status.skipped
                    || status == DatasetProcessingCheckpoint.Status.needs_review) {
                checkpoint.setFinishedAt(Instant.now());
            }
        }
        if (body.get("attempts") != null) {
            checkpoint.setAttempts(Integer.parseInt(String.valueOf(body.get("attempts"))));
        }
        if (body.containsKey("lastError")) {
            checkpoint.setLastError(stringValue(body.get("lastError"), null));
        }
        Object payload = body.get("checkpointPayload");
        if (payload instanceof Map<?, ?> map) {
            checkpoint.setCheckpointPayload(map.entrySet().stream()
                    .collect(Collectors.toMap(e -> String.valueOf(e.getKey()), Map.Entry::getValue)));
        }

        return toDto(checkpointDao.save(checkpoint));
    }

    @PostMapping("/publication")
    @Transactional
    public Map<String, Object> createPublication(
            @RequestHeader("X-Internal-Secret") String secret,
            @RequestBody Map<String, Object> body) throws Exception {
        checkSecret(secret);

        String username = stringValue(body.get("username"), "ADMIN");
        User author = userDao.findByUserName(username)
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "User not found: " + username));
        String videoUrl = requiredString(body, "videoUrl");
        Publication publication = publicationDao.findFirstByVideoUrl(videoUrl)
                .orElseGet(() -> {
                    try {
                        return publicationService.createPublication(
                                author.getId(),
                                requiredString(body, "title"),
                                requiredString(body, "description"),
                                videoUrl,
                                listOfStrings(body.get("tags")));
                    } catch (Exception e) {
                        throw new ResponseStatusException(HttpStatus.INTERNAL_SERVER_ERROR, e.getMessage(), e);
                    }
                });

        publication.setCanonicalDataset(booleanValue(body.get("canonicalDataset"), true));
        publication.setDatasetBatchId(stringValue(body.get("datasetBatchId"), publication.getDatasetBatchId()));
        publication.setTreeId(stringValue(body.get("treeId"), publication.getTreeId()));
        publication.setTreeName(stringValue(body.get("treeName"), publication.getTreeName()));
        publication.setTreeType(stringValue(body.get("treeType"), publication.getTreeType()));
        publication.setTreeSubtype(stringValue(body.get("treeSubtype"), publication.getTreeSubtype()));
        publication.setTreePathNames(listOfStrings(body.get("treePathNames")));
        publication.setClipStartSeconds(doubleValue(body.get("clipStartSeconds")));
        publication.setClipEndSeconds(doubleValue(body.get("clipEndSeconds")));
        publication.setPrimaryTechnique(stringValue(body.get("primaryTechnique"), publication.getPrimaryTechnique()));
        publication.setPrimaryPosition(stringValue(body.get("primaryPosition"), publication.getPrimaryPosition()));
        publication.setLanguage(stringValue(body.get("language"), publication.getLanguage()));
        publication.setLevelTarget(stringValue(body.get("levelTarget"), publication.getLevelTarget()));
        publication.setCurated(publication.isCanonicalDataset());
        publication = publicationDao.save(publication);

        ensureQueuedCheckpoint(publication);

        return Map.of(
                "id", publication.getId(),
                "title", publication.getTitle(),
                "videoUrl", publication.getVideoUrl(),
                "status", publication.getStatus().name(),
                "datasetBatchId", publication.getDatasetBatchId() != null ? publication.getDatasetBatchId() : "",
                "treeId", publication.getTreeId() != null ? publication.getTreeId() : ""
        );
    }

    private void ensureQueuedCheckpoint(Publication publication) {
        if (publication.getDatasetBatchId() == null || publication.getDatasetBatchId().isBlank()) {
            return;
        }
        DatasetProcessingCheckpoint checkpoint = checkpointDao
                .findByBatchIdAndPublication_Id(publication.getDatasetBatchId(), publication.getId())
                .orElseGet(() -> new DatasetProcessingCheckpoint(
                        publication.getDatasetBatchId(),
                        publication,
                        publication.getTreeId()));
        if (checkpoint.getStatus() != DatasetProcessingCheckpoint.Status.completed) {
            checkpoint.setStatus(DatasetProcessingCheckpoint.Status.queued);
        }
        checkpoint.setTreeId(publication.getTreeId());
        checkpointDao.save(checkpoint);
    }

    @PostMapping("/{publicationId}/start-analysis")
    @ResponseStatus(HttpStatus.ACCEPTED)
    @Transactional
    public Map<String, Object> startAnalysis(
            @RequestHeader("X-Internal-Secret") String secret,
            @PathVariable Long publicationId,
            @RequestBody(required = false) Map<String, Object> body) throws Exception {
        checkSecret(secret);
        Publication publication = publicationDao.findById(publicationId)
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "Publication not found"));

        if (publication.getStatus() == Publication.PublicationStatus.COMPLETED) {
            syncCheckpointFromPublication(
                    publication,
                    DatasetProcessingCheckpoint.Status.completed,
                    "already_completed");
            return Map.of(
                    "publicationId", publicationId,
                    "status", "already_completed",
                    "publicationStatus", publication.getStatus().name());
        }

        if (publication.getStatus() == Publication.PublicationStatus.PROCESSING) {
            syncCheckpointFromPublication(
                    publication,
                    DatasetProcessingCheckpoint.Status.running,
                    "already_processing");
            return Map.of(
                    "publicationId", publicationId,
                    "status", "already_processing",
                    "publicationStatus", publication.getStatus().name());
        }

        boolean autoTag = body == null || booleanValue(body.get("autoTag"), true);
        boolean biometricTracking = body != null && booleanValue(body.get("biometricTracking"), false);
        analysisOrchestratorService.startAnalysis(publicationId, autoTag, biometricTracking);
        return Map.of("publicationId", publicationId, "status", "accepted");
    }

    private void syncCheckpointFromPublication(
            Publication publication,
            DatasetProcessingCheckpoint.Status status,
            String phase) {
        if (publication.getDatasetBatchId() == null || publication.getDatasetBatchId().isBlank()) {
            return;
        }

        DatasetProcessingCheckpoint checkpoint = checkpointDao
                .findByBatchIdAndPublication_Id(publication.getDatasetBatchId(), publication.getId())
                .orElseGet(() -> new DatasetProcessingCheckpoint(
                        publication.getDatasetBatchId(),
                        publication,
                        publication.getTreeId()));

        if (checkpoint.getStatus() == DatasetProcessingCheckpoint.Status.completed
                && status != DatasetProcessingCheckpoint.Status.completed) {
            return;
        }

        checkpoint.setTreeId(publication.getTreeId());
        checkpoint.setStatus(status);
        if (status == DatasetProcessingCheckpoint.Status.running && checkpoint.getStartedAt() == null) {
            checkpoint.setStartedAt(Instant.now());
        }
        if (status == DatasetProcessingCheckpoint.Status.completed
                || status == DatasetProcessingCheckpoint.Status.failed
                || status == DatasetProcessingCheckpoint.Status.skipped
                || status == DatasetProcessingCheckpoint.Status.needs_review) {
            checkpoint.setFinishedAt(Instant.now());
        }
        if (status == DatasetProcessingCheckpoint.Status.completed) {
            checkpoint.setLastError(null);
        }
        checkpoint.setCheckpointPayload(Map.of(
                "phase", phase,
                "publicationStatus", publication.getStatus().name()));
        checkpointDao.save(checkpoint);
    }

    @GetMapping("/{publicationId}/status")
    public Map<String, Object> publicationStatus(
            @RequestHeader("X-Internal-Secret") String secret,
            @PathVariable Long publicationId) {
        checkSecret(secret);
        Publication publication = publicationDao.findById(publicationId)
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "Publication not found"));
        return Map.of(
                "id", publication.getId(),
                "status", publication.getStatus().name()
        );
    }

    private void checkSecret(String secret) {
        if (!internalSecret.equals(secret)) {
            throw new ResponseStatusException(HttpStatus.UNAUTHORIZED, "Invalid X-Internal-Secret");
        }
    }

    private String requiredString(Map<String, Object> body, String key) {
        Object value = body.get(key);
        if (value == null || String.valueOf(value).isBlank()) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Missing " + key);
        }
        return String.valueOf(value);
    }

    private String stringValue(Object value, String fallback) {
        if (value == null) {
            return fallback;
        }
        String text = String.valueOf(value).trim();
        return text.isEmpty() ? fallback : text;
    }

    private boolean booleanValue(Object value, boolean fallback) {
        return value == null ? fallback : Boolean.parseBoolean(String.valueOf(value));
    }

    private Double doubleValue(Object value) {
        if (value == null || String.valueOf(value).isBlank()) {
            return null;
        }
        return Double.valueOf(String.valueOf(value));
    }

    private List<String> listOfStrings(Object value) {
        if (!(value instanceof List<?> values)) {
            return List.of();
        }
        return values.stream()
                .map(String::valueOf)
                .filter(text -> !text.isBlank())
                .collect(Collectors.toList());
    }

    private Map<String, Object> toDto(DatasetProcessingCheckpoint checkpoint) {
        return Map.of(
                "id", checkpoint.getId(),
                "batchId", checkpoint.getBatchId(),
                "publicationId", checkpoint.getPublication().getId(),
                "treeId", checkpoint.getTreeId() != null ? checkpoint.getTreeId() : "",
                "status", checkpoint.getStatus().name(),
                "attempts", checkpoint.getAttempts(),
                "lastError", checkpoint.getLastError() != null ? checkpoint.getLastError() : "",
                "startedAt", checkpoint.getStartedAt() != null ? checkpoint.getStartedAt().toString() : "",
                "finishedAt", checkpoint.getFinishedAt() != null ? checkpoint.getFinishedAt().toString() : "",
                "checkpointPayload", checkpoint.getCheckpointPayload() != null ? checkpoint.getCheckpointPayload() : Map.of()
        );
    }
}
