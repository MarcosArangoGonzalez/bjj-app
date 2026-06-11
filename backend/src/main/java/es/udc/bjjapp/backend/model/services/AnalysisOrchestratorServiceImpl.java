package es.udc.bjjapp.backend.model.services;

import es.udc.bjjapp.backend.model.entities.Annotation;
import es.udc.bjjapp.backend.model.entities.AnnotationDao;
import es.udc.bjjapp.backend.model.entities.KnowledgeChunkDao;
import es.udc.bjjapp.backend.model.entities.KnowledgeUnitDao;
import es.udc.bjjapp.backend.model.entities.ProcessingJob;
import es.udc.bjjapp.backend.model.entities.ProcessingJobDao;
import es.udc.bjjapp.backend.model.entities.Publication;
import es.udc.bjjapp.backend.model.entities.PublicationDao;
import es.udc.bjjapp.backend.model.entities.Tag;
import es.udc.bjjapp.backend.model.exceptions.InstanceNotFoundException;
import es.udc.bjjapp.backend.rest.dtos.DetectedFrameDto;
import es.udc.bjjapp.backend.rest.dtos.PythonCallbackDto;

import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.core.task.TaskRejectedException;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.stream.Collectors;

@Service
public class AnalysisOrchestratorServiceImpl implements AnalysisOrchestratorService {

    private static final Logger logger = LoggerFactory.getLogger(AnalysisOrchestratorServiceImpl.class);

    @Autowired
    private PublicationDao publicationDao;

    @Autowired
    private KnowledgeChunkDao knowledgeChunkDao;

    @Autowired
    private KnowledgeUnitDao knowledgeUnitDao;

    @Autowired
    private AiServiceDispatcher aiServiceDispatcher;

    @Autowired
    private AnnotationDao annotationDao;

    @Autowired
    private ProcessingJobDao processingJobDao;

    @Autowired
    private TagService tagService;

    private final ObjectMapper objectMapper = new ObjectMapper();

    // -------------------------------------------------------------------------
    // Public API
    // -------------------------------------------------------------------------

    @Override
    @Transactional
    public void startAnalysis(Long publicationId, boolean autoTag, boolean biometricTracking) throws InstanceNotFoundException {
        startAnalysis(publicationId, autoTag, biometricTracking, false);
    }

    @Override
    @Transactional
    public void startAnalysis(Long publicationId, boolean autoTag, boolean biometricTracking, boolean force) throws InstanceNotFoundException {
        Publication publication = publicationDao.findById(publicationId)
                .orElseThrow(() -> new InstanceNotFoundException("Publication", publicationId));

        // Allow normal analysis from UPLOADED/ERROR. Force re-analysis also accepts COMPLETED.
        Publication.PublicationStatus status = publication.getStatus();
        boolean canAnalyze = status == Publication.PublicationStatus.UPLOADED
                || status == Publication.PublicationStatus.ERROR
                || (force && status == Publication.PublicationStatus.COMPLETED);
        if (!canAnalyze) {
            throw new IllegalStateException(
                    "Publication " + publicationId + " cannot be analysed in state: " + status);
        }

        // Re-analysis must remove stale derived data to avoid mixed runs and UNIQUE(publicationid,frameindex) conflicts.
        if (status == Publication.PublicationStatus.ERROR || force) {
            annotationDao.deleteByPublication_Id(publicationId);
            publication.setCombatStory(null);
            publication.setMetadataConfidence(null);
            publication.setPrimaryDetectedClass(null);
            publication.setKnowledgeUnitsCreated(false);
            publication.setRagReviewed(false);
            publication.setRagEnabled(false);
            publication.setRagReviewedBy(null);
            publication.setRagReviewedAt(null);
            publication.setVectorized(false);
            publication.setPublished(false);
            knowledgeUnitDao.deleteByPublication_Id(publicationId);
            logger.info("[Orchestrator] Cleared previous analysis artifacts for re-analysis of publicationId={}", publicationId);
        }

        publication.setStatus(Publication.PublicationStatus.PROCESSING);
        // Flush so the PROCESSING status is visible to readers before Python starts.
        publicationDao.save(publication);

        // Dispatch via a separate @Async bean to avoid Spring proxy self-invocation limits.
        // If the task queue is full, AbortPolicy throws TaskRejectedException — mark ERROR immediately.
        try {
            aiServiceDispatcher.dispatch(publicationId, publication.getVideoUrl(), autoTag, biometricTracking);
        } catch (TaskRejectedException e) {
            publication.setStatus(Publication.PublicationStatus.ERROR);
            publicationDao.save(publication);
            logger.error("[Orchestrator] Task queue full — marking ERROR for publicationId={}", publicationId, e);
            return;
        }

        // Register a persistent job record so the local Python worker can poll it.
        ProcessingJob job = new ProcessingJob(publication, ProcessingJob.Type.video_analysis);
        processingJobDao.save(job);

        logger.info("[Orchestrator] Analysis pipeline started for publicationId={}", publicationId);
    }

    @Override
    @Transactional
    public void processWebhookResult(PythonCallbackDto callbackDto) {
        Long publicationId = callbackDto.getPublicationId();
        Publication publication = publicationDao.findById(publicationId).orElse(null);

        if (publication == null) {
            logger.error("[Orchestrator] Webhook received for unknown publicationId={}", publicationId);
            return;
        }

        // 1. Gestión de Errores del Pipeline
        if ("error".equalsIgnoreCase(callbackDto.getStatus())) {
            publication.setStatus(Publication.PublicationStatus.ERROR);
            publicationDao.save(publication);
            logger.error("[Orchestrator] Python reported error for publicationId={}: {}", 
                        publicationId, callbackDto.getErrorMessage());
            return;
        }

        // 2. FASE 4: Persistir el Combat Story (Resumen Ejecutivo)
        // El DTO y la entidad coinciden en tipo: List<Map<String, Object>>
        // Hibernate 6 serializa automáticamente a JSONB con @JdbcTypeCode(SqlTypes.JSON)
        if (callbackDto.getCombatStory() != null && !callbackDto.getCombatStory().isEmpty()) {
            publication.setCombatStory(callbackDto.getCombatStory());
            logger.info("[Orchestrator] Combat story saved ({} blocks) for publicationId={}", 
                        callbackDto.getCombatStory().size(), publicationId);
        }

        // 3. Procesamiento y persistencia de frames
        List<DetectedFrameDto> frames = callbackDto.getFrames();
        if (frames != null && !frames.isEmpty()) {
            processAndSaveDetectedFrames(publication, frames);
        }

        // 4. Calcular la clase predominante para la carátula de la publicación
        updatePrimaryDetectedClass(publication, callbackDto);
        updateCurationMetadata(publication, callbackDto);

        // 4b. Extraer y persistir tags de la IA en Publication.tags.
        // Canonical dataset publications keep their curated seed tags as the
        // source of truth; frame-level AI tags remain available in annotations.
        if (publication.isCanonicalDataset()) {
            logger.info("[Orchestrator] Skipping AI tag merge for canonical publicationId={}", publicationId);
        } else {
            applyAiTagsToPublication(publication, callbackDto);
        }

        // 5. Cierre de Transacción
        publication.setStatus(Publication.PublicationStatus.COMPLETED);
        publicationDao.save(publication);

        logger.info("[Orchestrator] Pipeline finished successfully for publicationId={}", publicationId);
    }

    /**
     * Persiste cada frame individualmente en la tabla de anotaciones.
     */
    private void processAndSaveDetectedFrames(Publication publication, List<DetectedFrameDto> frames) {
        int failedFrames = 0;
        Map<Integer, DetectedFrameDto> uniqueFrames = new HashMap<>();

        for (DetectedFrameDto frame : frames) {
            if (frame == null || frame.getFrameIndex() == null) {
                continue;
            }
            DetectedFrameDto current = uniqueFrames.get(frame.getFrameIndex());
            if (current == null || scoreFrame(frame) > scoreFrame(current)) {
                uniqueFrames.put(frame.getFrameIndex(), frame);
            }
        }

        List<DetectedFrameDto> dedupedFrames = uniqueFrames.values().stream()
                .sorted(Comparator.comparing(DetectedFrameDto::getFrameIndex))
                .toList();

        for (DetectedFrameDto frame : dedupedFrames) {
            try {
                Map<String, Object> jointAngles = frame.getJointAngles() != null
                        ? objectMapper.convertValue(frame.getJointAngles(), new TypeReference<>() {})
                        : null;

                String feedback = frame.getFeedback() != null ? frame.getFeedback() : "Sin feedback biomecánico";

                Annotation annotation = new Annotation(
                        publication,
                        frame.getFrameIndex(),
                        frame.getTimestampSeconds(),
                        frame.getDetectedClass(),
                        frame.getConfidence(),
                        jointAngles,
                        feedback
                );
                
                // Campos nuevos de la Fase 2/5C
                annotation.setSuggestedTags(frame.getSuggestedTags());
                annotation.setPlayerRole(frame.getPlayerRole()); // Nuevo campo player_role

                annotationDao.save(annotation);

            } catch (Exception e) {
                failedFrames++;
                if (failedFrames <= 5) { // Evitar spam en logs si falla todo el lote
                    logger.error("[Orchestrator] Failed to persist frame {}: {}", frame.getFrameIndex(), e.getMessage());
                }
            }
        }

        if (failedFrames > 0) {
            logger.warn("[Orchestrator] Finished with {} frame persistence failures for publicationId={}", 
                        failedFrames, publication.getId());
        }
    }

    private double scoreFrame(DetectedFrameDto frame) {
        double confidence = frame.getConfidence() != null ? frame.getConfidence() : 0.0;
        String detectedClass = frame.getDetectedClass() != null ? frame.getDetectedClass().toLowerCase() : "";
        int categoryPriority = 1;
        if (detectedClass.contains("armbar")
                || detectedClass.contains("kimura")
                || detectedClass.contains("triangle")
                || detectedClass.contains("choke")
                || detectedClass.contains("guillotine")
                || detectedClass.contains("lock")
                || detectedClass.contains("americana")) {
            categoryPriority = 3;
        } else if (detectedClass.contains("pass")
                || detectedClass.contains("sweep")
                || detectedClass.contains("reversal")
                || detectedClass.contains("takedown")
                || detectedClass.contains("transition")
                || detectedClass.contains("back_take")) {
            categoryPriority = 2;
        }
        return categoryPriority * 10_000 + confidence;
    }

    /**
     * Persiste la técnica de mayor jerarquía del vídeo.
     *
     * Orden de precedencia:
     * 1. Python ya calculó primary_detected_class con jerarquía SUBMISSION>TRANSITION>POSITION → usar directamente.
     * 2. Calcular desde combat_story con la misma jerarquía.
     * 3. Fallback de frecuencia sobre frames (legacy, excluye Scramble/standing).
     */
    private void updatePrimaryDetectedClass(Publication publication, PythonCallbackDto callbackDto) {
        // 1. Python-computed value (highest fidelity — hierarchy-based)
        String pythonPrimary = callbackDto.getPrimaryDetectedClass();
        if (pythonPrimary != null && !pythonPrimary.isBlank() && !pythonPrimary.equalsIgnoreCase("Scramble")) {
            publication.setPrimaryDetectedClass(pythonPrimary);
            return;
        }

        // 2. Derive from combat_story blocks using category hierarchy
        List<Map<String, Object>> story = callbackDto.getCombatStory();
        if (story != null && !story.isEmpty()) {
            Map<String, Integer> hierarchy = Map.of("SUBMISSION", 3, "TRANSITION", 2, "POSITION", 1);
            story.stream()
                .max(Comparator.comparingInt(b -> {
                    int catScore = hierarchy.getOrDefault((String) b.get("category"), 0) * 1000;
                    Object conf = b.get("confidence");
                    int confScore = (conf instanceof Number) ? ((Number) conf).intValue() : 0;
                    return catScore + confScore;
                }))
                .map(b -> {
                    String tech = (String) b.get("technique");
                    return (tech != null && !tech.isBlank()) ? tech : (String) b.get("label");
                })
                .filter(t -> t != null && !t.isBlank())
                .ifPresent(publication::setPrimaryDetectedClass);

            if (publication.getPrimaryDetectedClass() != null) return;
        }

        // 3. Legacy frequency fallback from individual frames (excludes noise)
        List<DetectedFrameDto> frames = callbackDto.getFrames();
        if (frames != null && !frames.isEmpty()) {
            String primaryClass = frames.stream()
                .map(DetectedFrameDto::getDetectedClass)
                .filter(c -> c != null
                          && !c.equalsIgnoreCase("Scramble")
                          && !c.equalsIgnoreCase("technique_unknown")
                          && !c.equalsIgnoreCase("standing"))
                .collect(Collectors.groupingBy(c -> c, Collectors.counting()))
                .entrySet().stream()
                .max(Map.Entry.comparingByValue())
                .map(Map.Entry::getKey)
                .orElse("Scramble");
            publication.setPrimaryDetectedClass(primaryClass);
        }
    }

    private void updateCurationMetadata(Publication publication, PythonCallbackDto callbackDto) {
        if (publication.getSourceType() == null || publication.getSourceType().isBlank()) {
            publication.setSourceType(inferSourceType(publication.getVideoUrl()));
        }

        if (publication.getPrimaryTechnique() == null || publication.getPrimaryTechnique().isBlank()) {
            findDominantStoryValue(callbackDto.getCombatStory(), "SUBMISSION", "TRANSITION")
                    .ifPresent(publication::setPrimaryTechnique);
        }

        if (publication.getPrimaryPosition() == null || publication.getPrimaryPosition().isBlank()) {
            findDominantStoryValue(callbackDto.getCombatStory(), "POSITION")
                    .ifPresent(publication::setPrimaryPosition);
        }

        if (publication.getLanguage() == null || publication.getLanguage().isBlank()) {
            publication.setLanguage("en");
        }

        publication.setMetadataConfidence(buildMetadataConfidence(callbackDto));
    }

    private java.util.Optional<String> findDominantStoryValue(List<Map<String, Object>> story, String... categories) {
        if (story == null || story.isEmpty()) {
            return java.util.Optional.empty();
        }
        Set<String> allowed = Set.of(categories);
        return story.stream()
                .filter(Objects::nonNull)
                .filter(block -> allowed.contains(String.valueOf(block.get("category"))))
                .max(Comparator.comparingInt(block -> {
                    Object conf = block.get("confidence");
                    return conf instanceof Number ? ((Number) conf).intValue() : 0;
                }))
                .map(block -> {
                    String technique = block.get("technique") instanceof String ? (String) block.get("technique") : null;
                    String label = block.get("label") instanceof String ? (String) block.get("label") : null;
                    return technique != null && !technique.isBlank() ? technique : label;
                })
                .filter(value -> value != null && !value.isBlank());
    }

    private Map<String, Object> buildMetadataConfidence(PythonCallbackDto callbackDto) {
        double frameAverage = 0.0;
        if (callbackDto.getFrames() != null && !callbackDto.getFrames().isEmpty()) {
            frameAverage = callbackDto.getFrames().stream()
                    .map(DetectedFrameDto::getConfidence)
                    .filter(Objects::nonNull)
                    .mapToDouble(Double::doubleValue)
                    .average()
                    .orElse(0.0);
        }

        double storyAverage = 0.0;
        if (callbackDto.getCombatStory() != null && !callbackDto.getCombatStory().isEmpty()) {
            storyAverage = callbackDto.getCombatStory().stream()
                    .map(block -> block.get("confidence"))
                    .filter(Number.class::isInstance)
                    .map(Number.class::cast)
                    .mapToDouble(Number::doubleValue)
                    .average()
                    .orElse(0.0);
        }

        return Map.of(
                "analysis_average_confidence", frameAverage,
                "story_average_confidence", storyAverage,
                "frame_count", callbackDto.getFrames() != null ? callbackDto.getFrames().size() : 0,
                "story_block_count", callbackDto.getCombatStory() != null ? callbackDto.getCombatStory().size() : 0
        );
    }

    private String inferSourceType(String videoUrl) {
        if (videoUrl == null || videoUrl.isBlank()) {
            return null;
        }
        String lowered = videoUrl.trim().toLowerCase();
        if (lowered.startsWith("local:")) {
            return "local";
        }
        if (lowered.contains("youtube.com") || lowered.contains("youtu.be")) {
            return "youtube";
        }
        if (lowered.startsWith("http://") || lowered.startsWith("https://")) {
            return "direct_url";
        }
        return "direct_url";
    }

    /**
     * Extracts canonical tags from the AI analysis result and merges them into
     * Publication.tags without removing existing manual tags.
     *
     * Strategy:
     * 1. Aggregate suggested_tags from all frames by frequency (top 5, min 2 appearances).
     * 2. Add a position tag derived from primaryDetectedClass.
     * 3. Add a category tag derived from the dominant combat_story block.
     * 4. Each name is resolved via TagService (normalize → dedup → create if new).
     */
    private void applyAiTagsToPublication(Publication publication, PythonCallbackDto dto) {
        // Guard JPA: collection must not be null in async context
        if (publication.getTags() == null) {
            publication.setTags(new HashSet<>());
        }

        Set<String> rawTagNames = new LinkedHashSet<>();

        // 1. Aggregate suggested_tags from all frames by frequency
        if (dto.getFrames() != null) {
            Map<String, Long> freq = new HashMap<>();
            for (DetectedFrameDto frame : dto.getFrames()) {
                if (frame.getSuggestedTags() == null) continue;
                for (Map<String, Object> entry : frame.getSuggestedTags()) {
                    String name = (String) entry.get("tag");
                    if (name != null && !name.isBlank()) {
                        freq.merge(name.trim(), 1L, Long::sum);
                    }
                }
            }
            freq.entrySet().stream()
                .filter(e -> e.getValue() >= 2)
                .sorted(Map.Entry.<String, Long>comparingByValue().reversed())
                .limit(5)
                .map(Map.Entry::getKey)
                .forEach(rawTagNames::add);
        }

        // 2. Position tag from primaryDetectedClass
        String posTag = mapToPositionTag(dto.getPrimaryDetectedClass());
        if (posTag != null) rawTagNames.add(posTag);

        // 3. Category tag from dominant combat_story block
        String catTag = mapToCategoryTag(dto.getCombatStory());
        if (catTag != null) rawTagNames.add(catTag);

        // 4. Resolve each name (normalize + dedup + create if genuinely new)
        for (String rawName : rawTagNames) {
            try {
                Tag tag = tagService.resolveOrCreate(rawName);
                publication.getTags().add(tag);
            } catch (Exception e) {
                logger.warn("[Orchestrator] Skipping invalid tag '{}': {}", rawName, e.getMessage());
            }
        }
    }

    private String mapToPositionTag(String primaryDetectedClass) {
        if (primaryDetectedClass == null) return null;
        String base = primaryDetectedClass.toLowerCase().replaceAll("[12]$", "").trim();
        return switch (base) {
            case "mount"        -> "mount";
            case "side_control" -> "side_control";
            case "back"         -> "back_control";
            case "closed_guard" -> "closed_guard";
            case "open_guard"   -> "open_guard";
            case "half_guard"   -> "half_guard";
            case "turtle"       -> "turtle";
            case "5050_guard"   -> "5050_guard";
            default             -> null;
        };
    }

    private String mapToCategoryTag(List<Map<String, Object>> story) {
        if (story == null || story.isEmpty()) return null;
        Map<String, Integer> priority = Map.of("SUBMISSION", 3, "TRANSITION", 2, "POSITION", 1);
        return story.stream()
            .max(Comparator.comparingInt(b -> priority.getOrDefault((String) b.get("category"), 0)))
            .map(b -> (String) b.get("technique"))
            .map(t -> switch (t == null ? "" : t.toLowerCase()) {
                case "joint_lock" -> "joint_lock";
                case "guard_pass" -> "guard_pass";
                case "sweep"      -> "sweep";
                case "choke"      -> "choke";
                case "takedown"   -> "takedown";
                default           -> null;
            })
            .orElse(null);
    }
}
