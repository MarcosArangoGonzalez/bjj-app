package es.udc.bjjapp.backend.rest.controllers;

import es.udc.bjjapp.backend.model.entities.KnowledgeUnit;
import es.udc.bjjapp.backend.model.entities.KnowledgeUnitDao;
import es.udc.bjjapp.backend.model.entities.Publication;
import es.udc.bjjapp.backend.model.entities.PublicationDao;
import es.udc.bjjapp.backend.model.entities.Tag;
import es.udc.bjjapp.backend.model.exceptions.InstanceNotFoundException;
import jakarta.transaction.Transactional;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;

import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

/**
 * Phase 5C: Internal API controller for Data Flywheel integration.
 *
 * <p>These endpoints are called by the Python AI service to fetch publications
 * for vectorization and mark them as vectorized after processing.
 *
 * <p>Security: All endpoints validate the {@code X-Internal-Secret} header.
 * Unauthenticated requests (no JWT required) — internal microservice communication only.
 */
@RestController
@RequestMapping("/api/v1/publications")
public class InternalController {

    @Autowired
    private PublicationDao publicationDao;

    @Autowired
    private KnowledgeUnitDao knowledgeUnitDao;

    @Value("${project.ai-service.internal-secret}")
    private String internalSecret;

    /**
     * Returns all publications pending vectorization to ChromaDB.
     *
     * <p>Query criteria:
     * <ul>
     *   <li>status = COMPLETED (analysis finished)</li>
     *   <li>vectorized = false (not yet added to ChromaDB)</li>
     * </ul>
     *
     * <p>Response format:
     * <pre>
     * [
     *   {
     *     "id": 123,
     *     "title": "Triangle from guard",
     *     "description": "Basic triangle choke setup from closed guard",
     *     "primaryDetectedClass": "triangle_choke",
     *     "tagNames": ["guard", "choke", "beginner"]
     *   }
     * ]
     * </pre>
     *
     * @param secret X-Internal-Secret header value
     * @return List of publication DTOs pending vectorization
     */
    @GetMapping("/vectorization-pending")
    public List<Map<String, Object>> getVectorizationPending(
            @RequestHeader("X-Internal-Secret") String secret) {

        validateInternalSecret(secret);

        List<Publication> publications = publicationDao
                .findByVectorizedFalseAndRagEnabledTrueAndStatus(Publication.PublicationStatus.COMPLETED);

        return publications.stream()
                .map(this::toPublicationDto)
                .collect(Collectors.toList());
    }

    @GetMapping("/completed-for-rag")
    public List<Map<String, Object>> getCompletedForRag(
            @RequestHeader("X-Internal-Secret") String secret) {

        validateInternalSecret(secret);

        return publicationDao.findByStatusAndRagEnabledTrueOrderByCreatedAtAsc(Publication.PublicationStatus.COMPLETED)
                .stream()
                .map(this::toPublicationDto)
                .collect(Collectors.toList());
    }

    @GetMapping("/knowledge-units-pending")
    public List<Map<String, Object>> getKnowledgeUnitsPending(
            @RequestHeader("X-Internal-Secret") String secret) {

        validateInternalSecret(secret);

        return publicationDao
                .findByVectorizedFalseAndRagEnabledTrueAndStatus(Publication.PublicationStatus.COMPLETED)
                .stream()
                .flatMap(pub -> knowledgeUnitDao.findByPublication_IdOrderByIdAsc(pub.getId()).stream())
                .map(this::toKnowledgeUnitDto)
                .collect(Collectors.toList());
    }

    /**
     * Marks a publication as vectorized after Python adds it to ChromaDB.
     *
     * <p>Updates: {@code vectorized = true}
     *
     * @param secret X-Internal-Secret header value
     * @param id     Publication ID to mark as vectorized
     * @throws ResponseStatusException 404 if publication not found
     */
    @PatchMapping("/{id}/vectorized")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    @Transactional
    public void markVectorized(
            @RequestHeader("X-Internal-Secret") String secret,
            @PathVariable Long id) {

        validateInternalSecret(secret);

        Publication publication = publicationDao.findById(id)
                .orElseThrow(() -> new ResponseStatusException(
                        HttpStatus.NOT_FOUND,
                        "Publication not found: " + id
                ));
        if (!publication.isRagEnabled()) {
            throw new ResponseStatusException(
                    HttpStatus.CONFLICT,
                    "Publication is not enabled for RAG: " + id
            );
        }

        publication.setVectorized(true);
        publicationDao.save(publication);
    }

    // ---------------------------------------------------------------------------
    // Private helpers
    // ---------------------------------------------------------------------------

    private void validateInternalSecret(String secret) {
        if (secret == null || !internalSecret.equals(secret)) {
            throw new ResponseStatusException(
                    HttpStatus.UNAUTHORIZED,
                    "Invalid or missing X-Internal-Secret header"
            );
        }
    }

    private Map<String, Object> toPublicationDto(Publication pub) {
        Map<String, Object> dto = new HashMap<>();
        dto.put("id", pub.getId());
        dto.put("title", pub.getTitle());
        dto.put("description", pub.getDescription());
        dto.put("primaryDetectedClass", pub.getPrimaryDetectedClass());
        dto.put("tagNames", pub.getTags().stream()
                .map(Tag::getName)
                .collect(Collectors.toList()));
        dto.put("combatStory", pub.getCombatStory());
        dto.put("sourceType", pub.getSourceType());
        dto.put("createdAt", pub.getCreatedAt() != null ? pub.getCreatedAt().toString() : null);
        dto.put("curated", pub.isCurated());
        dto.put("canonicalDataset", pub.isCanonicalDataset());
        dto.put("datasetBatchId", pub.getDatasetBatchId());
        dto.put("treeId", pub.getTreeId());
        dto.put("treeName", pub.getTreeName());
        dto.put("treeType", pub.getTreeType());
        dto.put("treeSubtype", pub.getTreeSubtype());
        dto.put("treePathNames", pub.getTreePathNames());
        dto.put("clipStartSeconds", pub.getClipStartSeconds());
        dto.put("clipEndSeconds", pub.getClipEndSeconds());
        dto.put("status", pub.getStatus() != null ? pub.getStatus().name() : null);
        dto.put("knowledgeUnitsCreated", pub.isKnowledgeUnitsCreated());
        dto.put("ragReviewed", pub.isRagReviewed());
        dto.put("ragEnabled", pub.isRagEnabled());
        return dto;
    }

    private Map<String, Object> toKnowledgeUnitDto(KnowledgeUnit unit) {
        Map<String, Object> dto = new HashMap<>();
        dto.put("knowledgeUnitId", unit.getKnowledgeUnitId());
        dto.put("publicationId", unit.getPublication().getId());
        dto.put("unitType", unit.getUnitType() != null ? unit.getUnitType().name() : null);
        dto.put("sourceType", unit.getSourceType());
        dto.put("content", unit.getContent());
        dto.put("metadata", unit.getMetadata());
        dto.put("embeddingVersion", unit.getEmbeddingVersion());
        dto.put("metadataVersion", unit.getMetadataVersion());
        return dto;
    }
}
