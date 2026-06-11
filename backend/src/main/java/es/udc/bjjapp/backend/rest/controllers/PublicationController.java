package es.udc.bjjapp.backend.rest.controllers;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import es.udc.bjjapp.backend.model.entities.Annotation;
import es.udc.bjjapp.backend.model.entities.AnnotationDao;
import es.udc.bjjapp.backend.model.entities.CustomizedPublicationDao;
import es.udc.bjjapp.backend.model.entities.Publication;
import es.udc.bjjapp.backend.model.entities.PublicationDao;
import es.udc.bjjapp.backend.model.exceptions.InstanceNotFoundException;
import es.udc.bjjapp.backend.model.exceptions.PermissionException;
import es.udc.bjjapp.backend.model.services.Block;
import es.udc.bjjapp.backend.model.services.PublicationService;
import es.udc.bjjapp.backend.model.services.StorageService;
import es.udc.bjjapp.backend.model.services.TagTaxonomy;
import es.udc.bjjapp.backend.rest.dtos.AnnotationDto;
import es.udc.bjjapp.backend.rest.dtos.CreatePublicationDto;
import es.udc.bjjapp.backend.rest.dtos.PublicationDto;
import es.udc.bjjapp.backend.rest.dtos.RagReviewDto;
import es.udc.bjjapp.backend.rest.dtos.UpdatePublicationDto;
import jakarta.validation.Valid;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.core.io.FileSystemResource;
import org.springframework.core.io.Resource;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.MediaTypeFactory;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.multipart.MultipartFile;
import org.springframework.web.server.ResponseStatusException;

import java.io.IOException;
import java.net.URI;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.time.Duration;
import java.util.UUID;

import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

/**
 * REST controller for Publication CRUD and search operations.
 * All endpoints require JWT authentication (USER role) except the search endpoint.
 */
@RestController
@RequestMapping("/api/v1/publications")
public class PublicationController {

    private static final Logger logger = LoggerFactory.getLogger(PublicationController.class);

    @Value("${project.storage.videos-dir:/tmp/storage/videos}")
    private String videosStorageDir;

    @Autowired
    private PublicationService publicationService;

    @Autowired
    private StorageService storageService;

    @Autowired
    private AnnotationDao annotationDao;

    @Autowired
    private PublicationDao publicationDao;

    private final ObjectMapper objectMapper = new ObjectMapper();

    // -------------------------------------------------------------------------
    // Mappers
    // -------------------------------------------------------------------------

    private PublicationDto toDto(Publication p) {
        PublicationDto dto = new PublicationDto();
        dto.setId(p.getId());
        dto.setTitle(p.getTitle());
        dto.setDescription(p.getDescription());
        dto.setVideoUrl(p.getVideoUrl());
        dto.setSourceType(inferSourceType(p.getVideoUrl()));
        dto.setStatus(p.getStatus());
        dto.setPublished(p.isPublished());
        dto.setKnowledgeUnitsCreated(p.isKnowledgeUnitsCreated());
        dto.setRagReviewed(p.isRagReviewed());
        dto.setRagEnabled(p.isRagEnabled());
        dto.setRagReviewedBy(p.getRagReviewedBy());
        dto.setRagReviewedAt(p.getRagReviewedAt());
        dto.setPrimaryDetectedClass(p.getPrimaryDetectedClass());
        dto.setPracticeType(TagTaxonomy.extractPracticeType(p.getTags()));
        dto.setPracticeTypes(TagTaxonomy.extractPracticeTypes(p.getTags()));
        dto.setCombatStory(p.getCombatStory());
        dto.setPrimaryTechnique(p.getPrimaryTechnique());
        dto.setPrimaryPosition(p.getPrimaryPosition());
        dto.setLanguage(p.getLanguage());
        dto.setAthletes(p.getAthletes());
        dto.setInstructor(p.getInstructor());
        dto.setEventName(p.getEventName());
        dto.setAcademy(p.getAcademy());
        dto.setLevelTarget(p.getLevelTarget());
        dto.setCuratorName(p.getCuratorName());
        dto.setCuratedAt(p.getCuratedAt());
        dto.setCurated(p.isCurated());
        dto.setCanonicalDataset(p.isCanonicalDataset());
        dto.setDatasetBatchId(p.getDatasetBatchId());
        dto.setTreeId(p.getTreeId());
        dto.setTreeName(p.getTreeName());
        dto.setTreeType(p.getTreeType());
        dto.setTreeSubtype(p.getTreeSubtype());
        dto.setTreePathNames(p.getTreePathNames());
        dto.setClipStartSeconds(p.getClipStartSeconds());
        dto.setClipEndSeconds(p.getClipEndSeconds());
        dto.setMetadataConfidence(p.getMetadataConfidence());
        dto.setCreatedAt(p.getCreatedAt());
        dto.setUpdatedAt(p.getUpdatedAt());
        if (p.getUser() != null) {
            dto.setAuthorId(p.getUser().getId());
            dto.setAuthorName(p.getUser().getFirstName() + " " + p.getUser().getLastName());
        }
        if (p.getTags() != null) {
            dto.setTags(p.getTags().stream()
                    .map(t -> t.getName())
                    .collect(Collectors.toList()));
        }
        return dto;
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

    private AnnotationDto toAnnotationDto(Annotation a) {
        AnnotationDto dto = new AnnotationDto();
        dto.setId(a.getId());
        dto.setFrameIndex(a.getFrameIndex());
        dto.setTimestampSeconds(a.getTimestampSeconds());
        dto.setDetectedClass(a.getDetectedClass());
        dto.setConfidence(a.getConfidence());
        dto.setJointAngles(writeJson(a.getJointAngles()));
        dto.setFeedback(a.getFeedback());
        dto.setSuggestedTags(writeJson(a.getSuggestedTags()));
        dto.setPlayerRole(a.getPlayerRole());
        dto.setCreatedAt(a.getCreatedAt());
        return dto;
    }

    private String writeJson(Object value) {
        if (value == null) {
            return null;
        }
        try {
            return objectMapper.writeValueAsString(value);
        } catch (JsonProcessingException e) {
            throw new IllegalStateException("Failed to serialize annotation JSON field", e);
        }
    }

    // -------------------------------------------------------------------------
    // Endpoints
    // -------------------------------------------------------------------------

    /**
     * Create a new publication (authenticated user becomes the author).
     * The publication is created with status UPLOADED so it can be analysed.
     */
    @PostMapping
    @ResponseStatus(HttpStatus.CREATED)
    public PublicationDto createPublication(
            @AuthenticationPrincipal Long userId,
            @RequestBody @Valid CreatePublicationDto dto) throws InstanceNotFoundException {
        String inferredSourceType = inferSourceType(dto.getVideoUrl());
        if (dto.getSourceType() != null
                && !dto.getSourceType().isBlank()
                && !dto.getSourceType().equals(inferredSourceType)) {
            throw new IllegalArgumentException("sourceType does not match videoUrl");
        }

        Publication created = publicationService.createPublication(
                userId,
                dto.getTitle(),
                dto.getDescription(),
                dto.getVideoUrl(),
                dto.getTags() != null ? dto.getTags() : List.of());
        created.setCanonicalDataset(dto.isCanonicalDataset());
        created.setDatasetBatchId(blankToNull(dto.getDatasetBatchId()));
        created.setTreeId(blankToNull(dto.getTreeId()));
        created.setTreeName(blankToNull(dto.getTreeName()));
        created.setTreeType(blankToNull(dto.getTreeType()));
        created.setTreeSubtype(blankToNull(dto.getTreeSubtype()));
        created.setTreePathNames(dto.getTreePathNames());
        created.setClipStartSeconds(dto.getClipStartSeconds());
        created.setClipEndSeconds(dto.getClipEndSeconds());
        created.setPrimaryTechnique(blankToNull(dto.getPrimaryTechnique()));
        created.setPrimaryPosition(blankToNull(dto.getPrimaryPosition()));
        created.setLanguage(blankToNull(dto.getLanguage()));
        created.setLevelTarget(blankToNull(dto.getLevelTarget()));
        created.setCurated(dto.isCanonicalDataset());
        publicationDao.save(created);
        return toDto(created);
    }

    private String blankToNull(String value) {
        if (value == null) {
            return null;
        }
        String trimmed = value.trim();
        return trimmed.isEmpty() ? null : trimmed;
    }

    /**
     * Get all publications belonging to the authenticated user, newest first.
     */
    @GetMapping("/mine")
    public List<PublicationDto> getMyPublications(@AuthenticationPrincipal Long userId) {
        return publicationDao.findByUserIdOrderByCreatedAtDesc(userId)
                .stream()
                .map(this::toDto)
                .collect(Collectors.toList());
    }

    /**
     * Lightweight status + annotation count for polling from the frontend.
     */
    @GetMapping("/{id}/status")
    public Map<String, Object> getPublicationStatus(@PathVariable Long id)
            throws InstanceNotFoundException {
        Publication pub = publicationService.findPublicationById(id);
        long count = annotationDao.countByPublication_Id(id);
        return Map.of(
                "id", pub.getId(),
                "status", pub.getStatus().name(),
                "annotationCount", count
        );
    }

    /**
     * Search / list publications with optional keyword and tag filters.
     * Supports pagination via page + size query params.
     */
    @GetMapping
    public BlockDto<PublicationDto> findPublications(
            @RequestParam(required = false) String keywords,
            @RequestParam(required = false) List<String> tags,
            @RequestParam(defaultValue = "false") boolean semantic,
            @RequestParam(defaultValue = "0") int page,
            @RequestParam(defaultValue = "12") int size) {

        Block<Publication> block = publicationService.findPublications(
                keywords, tags, semantic, page, size);

        List<PublicationDto> dtos = block.getItems().stream()
                .map(this::toDto)
                .collect(Collectors.toList());

        return new BlockDto<>(dtos, block.getExistMoreItems());
    }

    /**
     * Get a single publication by ID.
     */
    @GetMapping("/{id}")
    public PublicationDto getPublication(@PathVariable Long id)
            throws InstanceNotFoundException {
        return toDto(publicationService.findPublicationById(id));
    }

    /**
     * Delete a publication. Only the owner can delete it.
     */
    @DeleteMapping("/{id}")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    public void deletePublication(
            @AuthenticationPrincipal Long userId,
            @PathVariable Long id) throws InstanceNotFoundException, PermissionException {
        publicationService.deletePublication(userId, id);
    }

    /**
     * Update title, description and/or tags of a publication.
     * Only the owner can edit it.
     */
    @PatchMapping("/{id}")
    public PublicationDto updatePublication(
            @AuthenticationPrincipal Long userId,
            @PathVariable Long id,
            @RequestBody UpdatePublicationDto dto) throws InstanceNotFoundException, PermissionException {
        Publication updated = publicationService.updatePublication(
                userId, id,
                dto.getTitle(),
                dto.getDescription(),
                dto.getPracticeTypes() != null ? dto.getPracticeTypes() : (dto.getPracticeType() != null ? List.of(dto.getPracticeType()) : List.of()),
                dto.getTags() != null ? dto.getTags() : List.of(),
                dto.getPrimaryTechnique(),
                dto.getPrimaryPosition(),
                dto.getLanguage(),
                dto.getAthletes(),
                dto.getInstructor(),
                dto.getEventName(),
                dto.getAcademy(),
                dto.getLevelTarget());
        return toDto(updated);
    }

    /**
     * Toggle publish state of a publication (makes it visible / hidden in the public feed).
     * Only the owner can publish, and the publication must be COMPLETED.
     */
    @PostMapping("/{id}/publish")
    public PublicationDto publishPublication(
            @AuthenticationPrincipal Long userId,
            @PathVariable Long id) throws InstanceNotFoundException, PermissionException {
        return toDto(publicationService.publishPublication(userId, id));
    }

    @PostMapping("/{id}/rag-review")
    public PublicationDto reviewPublicationForRag(
            @AuthenticationPrincipal Long reviewerUserId,
            @PathVariable Long id,
            @RequestBody RagReviewDto dto) throws InstanceNotFoundException, PermissionException {
        return toDto(publicationService.reviewPublicationForRag(reviewerUserId, id, dto.isRagEnabled()));
    }

    /**
     * Get all AI-generated annotations (feedback frames) for a publication.
     */
    @GetMapping("/{id}/annotations")
    public List<AnnotationDto> getAnnotations(@PathVariable Long id)
            throws InstanceNotFoundException {
        // Ensure publication exists (throws InstanceNotFoundException if not)
        publicationService.findPublicationById(id);
        return annotationDao.findByPublication_IdOrderByFrameIndexAsc(id)
                .stream()
                .map(this::toAnnotationDto)
                .collect(Collectors.toList());
    }

    /**
     * Returns the combat_story timeline for a publication (list of position/technique blocks).
     * Returns 404 if the publication does not exist, empty list if analysis has not run yet.
     */
    @GetMapping("/{id}/story")
    public Object getCombatStory(@PathVariable Long id)
            throws InstanceNotFoundException {
        Publication pub = publicationService.findPublicationById(id);
        Object story = pub.getCombatStory();
        return story != null ? story : List.of();
    }

    /**
     * Returns a video for browser playback.
     * - local: scheme → streams from local filesystem (dev only)
     * - R2 object key (videos/...) → 302 redirect to a presigned R2 GET URL (production)
     */
    @GetMapping("/{id}/video")
    public ResponseEntity<?> streamOrRedirectVideo(@PathVariable Long id)
            throws InstanceNotFoundException {
        Publication pub = publicationService.findPublicationById(id);
        String videoUrl = pub.getVideoUrl();

        if (videoUrl == null || videoUrl.isBlank()) {
            throw new ResponseStatusException(HttpStatus.NOT_FOUND, "No video attached to this publication");
        }

        if (videoUrl.startsWith("local:")) {
            String storedName = videoUrl.substring("local:".length()).trim();
            if (storedName.isBlank() || storedName.contains("/") || storedName.contains("\\") || storedName.contains("..")) {
                throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Invalid local video reference");
            }
            Path path = Paths.get(videosStorageDir).resolve(storedName).normalize();
            Path baseDir = Paths.get(videosStorageDir).normalize();
            if (!path.startsWith(baseDir) || !Files.exists(path) || !Files.isReadable(path)) {
                throw new ResponseStatusException(HttpStatus.NOT_FOUND, "Local video file not found");
            }
            Resource resource = new FileSystemResource(path);
            MediaType mediaType = MediaTypeFactory.getMediaType(path.getFileName().toString())
                    .orElse(MediaType.APPLICATION_OCTET_STREAM);
            return ResponseEntity.ok()
                    .contentType(mediaType)
                    .contentLength(path.toFile().length())
                    .header(HttpHeaders.CONTENT_DISPOSITION, "inline; filename=\"" + storedName + "\"")
                    .body(resource);
        }

        // R2 object key — redirect to presigned URL
        if (storageService.isR2Enabled()) {
            String presignedUrl = storageService.presignDownload(videoUrl, Duration.ofMinutes(60));
            return ResponseEntity.status(HttpStatus.FOUND)
                    .location(URI.create(presignedUrl))
                    .build();
        }

        throw new ResponseStatusException(HttpStatus.NOT_FOUND, "Video not accessible in this environment");
    }

    /**
     * Generates a presigned PUT URL so the frontend can upload directly to Cloudflare R2.
     * Returns the objectKey (stored as videoUrl in the Publication) and the upload URL.
     * Falls back gracefully if R2 is not configured (for local dev).
     */
    @PostMapping("/presigned-upload")
    public Map<String, String> presignedUpload(
            @AuthenticationPrincipal Long userId,
            @RequestBody Map<String, String> body) {
        String filename = body.getOrDefault("filename", "video.mp4");
        String contentType = body.getOrDefault("contentType", "video/mp4");

        if (!storageService.isR2Enabled()) {
            throw new ResponseStatusException(HttpStatus.SERVICE_UNAVAILABLE,
                    "R2 storage is not configured. Use the /upload endpoint for local dev.");
        }

        String objectKey = storageService.generateObjectKey(filename);
        String uploadUrl = storageService.presignUpload(objectKey, contentType, Duration.ofMinutes(15));
        return Map.of("objectKey", objectKey, "uploadUrl", uploadUrl);
    }

    /**
     * Upload a local video file. Returns a {@code local:<uuid>.<ext>} reference
     * that can be passed as {@code videoUrl} to {@code createPublication}.
     * The file is stored in the shared volume readable by the AI service.
     */
    @PostMapping(value = "/upload", consumes = org.springframework.http.MediaType.MULTIPART_FORM_DATA_VALUE)
    public java.util.Map<String, String> uploadVideo(
            @AuthenticationPrincipal Long userId,
            @RequestParam("file") MultipartFile file) throws IOException {

        logger.info("[VideoUpload] Request received — userId={}, file={}, size={}",
                userId, file != null ? file.getOriginalFilename() : "NULL",
                file != null ? file.getSize() : 0);

        if (file.isEmpty()) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Uploaded file is empty");
        }

        String original = file.getOriginalFilename();
        String ext = (original != null && original.contains("."))
                ? original.substring(original.lastIndexOf('.'))
                : ".mp4";
        String storedName = UUID.randomUUID() + ext;

        Path dest = Paths.get(videosStorageDir).resolve(storedName);
        Files.createDirectories(dest.getParent());
        file.transferTo(dest);

        logger.info("[VideoUpload] userId={} stored '{}' as '{}'", userId, original, dest);
        return java.util.Map.of("videoUrl", "local:" + storedName);
    }

    /**
     * Returns tags that co-occur with the given keywords and/or selected tags
     * in COMPLETED publications, ordered by frequency descending.
     * Already-selected tags are excluded from the result.
     * Useful for progressive tag-based search narrowing in the UI.
     */
    @GetMapping("/recommended-tags")
    public List<TagRecommendationDto> getRecommendedTags(
            @RequestParam(required = false) String keywords,
            @RequestParam(required = false) List<String> tags,
            @RequestParam(defaultValue = "12") int limit) {

        return publicationService.findRecommendedTags(keywords, tags, limit)
                .stream()
                .map(r -> new TagRecommendationDto(r.name(), r.supportCount()))
                .collect(Collectors.toList());
    }

    public record TagRecommendationDto(String name, long supportCount) {}

    // -------------------------------------------------------------------------
    // Helper: pagination envelope
    // -------------------------------------------------------------------------

    public static class BlockDto<T> {
        private List<T> items;
        private boolean existMoreItems;

        public BlockDto(List<T> items, boolean existMoreItems) {
            this.items = items;
            this.existMoreItems = existMoreItems;
        }

        public List<T> getItems() { return items; }
        public boolean isExistMoreItems() { return existMoreItems; }
    }
}
