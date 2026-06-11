package es.udc.bjjapp.backend.model.services;

import es.udc.bjjapp.backend.model.entities.*;
import es.udc.bjjapp.backend.model.exceptions.InstanceNotFoundException;
import es.udc.bjjapp.backend.model.exceptions.PermissionException;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.data.domain.Slice;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.time.LocalDateTime;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

@Service
@Transactional
public class PublicationServiceImpl implements PublicationService {

    @Autowired
    private PublicationDao publicationDao;

    @Autowired
    private TagService tagService;

    @Autowired
    private PermissionChecker permissionChecker;

    @Autowired
    private KnowledgeUnitService knowledgeUnitService;

    // ────────────────────────────────────────────────────────────────────────────────
    // CRUD
    // ────────────────────────────────────────────────────────────────────────────────

    @Override
    public Publication createPublication(Long userId, String title, String description,
            String videoUrl, List<String> tagNames)
            throws InstanceNotFoundException {

        User user = permissionChecker.checkUser(userId);

        Publication publication = new Publication(
                title, description, videoUrl,
                Publication.PublicationStatus.UPLOADED, user);
        publication.setSourceType(inferSourceType(videoUrl));

        assignTags(publication, null, tagNames);

        return publicationDao.save(publication);
    }

    @Override
    public Publication updatePublication(Long userId, Long publicationId,
            String title, String description, List<String> practiceTypes, List<String> tagNames,
            String primaryTechnique, String primaryPosition, String language, List<String> athletes,
            String instructor, String eventName, String academy, String levelTarget)
            throws InstanceNotFoundException, PermissionException {

        User curator = permissionChecker.checkUser(userId);

        Publication publication = publicationDao.findById(publicationId)
                .orElseThrow(() -> new InstanceNotFoundException("Publication", publicationId));

        // Solo el propietario puede editar
        if (!isOwnerOrAdmin(publication, curator)) {
            throw new PermissionException();
        }

        publication.setTitle(title);
        publication.setDescription(description);
        publication.setPrimaryTechnique(blankToNull(primaryTechnique));
        publication.setPrimaryPosition(blankToNull(primaryPosition));
        publication.setLanguage(blankToNull(language));
        publication.setAthletes(normalizeNames(athletes));
        publication.setInstructor(blankToNull(instructor));
        publication.setEventName(blankToNull(eventName));
        publication.setAcademy(blankToNull(academy));
        publication.setLevelTarget(blankToNull(levelTarget));
        publication.setCuratorName(buildCuratorName(curator));
        publication.setCuratedAt(LocalDateTime.now());

        // Reemplazamos los tags completamente
        Set<Tag> existingTags = new HashSet<>(publication.getTags());
        publication.getTags().clear();
        assignTags(publication, practiceTypes, tagNames, existingTags);

        return publication; // @Transactional persiste el cambio automáticamente
    }

    @Override
    public void deletePublication(Long userId, Long publicationId)
            throws InstanceNotFoundException, PermissionException {

        User requester = permissionChecker.checkUser(userId);

        Publication publication = publicationDao.findById(publicationId)
                .orElseThrow(() -> new InstanceNotFoundException("Publication", publicationId));

        if (!isOwnerOrAdmin(publication, requester)) {
            throw new PermissionException();
        }

        publicationDao.delete(publication);
    }

    // ────────────────────────────────────────────────────────────────────────────────
    // BÚSQUEDA HÍBRIDA
    // ────────────────────────────────────────────────────────────────────────────────

    @Override
    @Transactional(readOnly = true)
    public Block<Publication> findPublications(String keywords, List<String> tagNames,
            boolean useSemanticSearch, int page, int size) {
        List<String> canonicalTagNames = tagNames == null
                ? null
                : tagNames.stream()
                        .map(TagTaxonomy::normalizeTagName)
                        .filter(name -> !name.isBlank())
                        .distinct()
                        .toList();

        float[] embedding = null;

        if (useSemanticSearch && keywords != null && !keywords.trim().isEmpty()) {
            // TODO: integrar aquí el cliente HTTP que llame al microservicio Python
            // para generar el embedding de 'keywords'.
            // embedding = embeddingClient.generateEmbedding(keywords);
            //
            // Por ahora, si se solicita búsqueda semántica sin cliente configurado
            // caemos en la búsqueda textual normal (embedding = null).
        }

        Slice<Publication> slice = publicationDao.find(keywords, canonicalTagNames, embedding, page, size);

        return new Block<>(slice.getContent(), slice.hasNext());
    }

    @Override
    @Transactional(readOnly = true)
    public Publication findPublicationById(Long publicationId) throws InstanceNotFoundException {
        return publicationDao.findById(publicationId)
                .orElseThrow(() -> new InstanceNotFoundException("Publication", publicationId));
    }

    @Override
    public Publication publishPublication(Long userId, Long publicationId)
            throws InstanceNotFoundException, PermissionException {

        User requester = permissionChecker.checkUser(userId);

        Publication publication = publicationDao.findById(publicationId)
                .orElseThrow(() -> new InstanceNotFoundException("Publication", publicationId));

        if (!isOwnerOrAdmin(publication, requester)) {
            throw new PermissionException();
        }

        if (publication.getStatus() != Publication.PublicationStatus.COMPLETED) {
            throw new PermissionException(); // only completed publications can be published
        }

        if (TagTaxonomy.extractPracticeTypes(publication.getTags()).isEmpty()) {
            throw new IllegalArgumentException("At least one practice type is required before publishing the session");
        }
        if (publication.getPrimaryTechnique() == null || publication.getPrimaryTechnique().isBlank()) {
            throw new IllegalArgumentException("Primary technique is required before publishing the session");
        }
        if (publication.getLanguage() == null || publication.getLanguage().isBlank()) {
            throw new IllegalArgumentException("Language is required before publishing the session");
        }
        boolean hasCanonicalTags = publication.getTags() != null
                && publication.getTags().stream().map(Tag::getName)
                .anyMatch(name -> !"gi".equals(name) && !"nogi".equals(name));
        if (!hasCanonicalTags) {
            throw new IllegalArgumentException("At least one canonical technical tag is required before publishing the session");
        }

        boolean nextPublished = !publication.isPublished();
        publication.setPublished(nextPublished); // toggle
        if (nextPublished) {
            knowledgeUnitService.regenerateForPublication(publication);
            publication.setKnowledgeUnitsCreated(true);
            publication.setRagReviewed(false);
            publication.setRagEnabled(false);
            publication.setRagReviewedBy(null);
            publication.setRagReviewedAt(null);
            publication.setVectorized(false);
        } else {
            publication.setRagEnabled(false);
            publication.setVectorized(false);
        }
        return publication;
    }

    @Override
    public Publication reviewPublicationForRag(Long reviewerUserId, Long publicationId, boolean ragEnabled)
            throws InstanceNotFoundException, PermissionException {

        User reviewer = permissionChecker.checkUser(reviewerUserId);
        if (reviewer.getRole() != User.RoleType.ADMIN && reviewer.getRole() != User.RoleType.PROFESSOR) {
            throw new PermissionException();
        }

        Publication publication = publicationDao.findById(publicationId)
                .orElseThrow(() -> new InstanceNotFoundException("Publication", publicationId));

        if (publication.getStatus() != Publication.PublicationStatus.COMPLETED || !publication.isPublished()) {
            throw new IllegalArgumentException("Publication must be published and COMPLETED before RAG review");
        }
        if (!publication.isKnowledgeUnitsCreated()) {
            knowledgeUnitService.regenerateForPublication(publication);
            publication.setKnowledgeUnitsCreated(true);
        }

        publication.setRagReviewed(true);
        publication.setRagEnabled(ragEnabled);
        publication.setRagReviewedBy(reviewerUserId);
        publication.setRagReviewedAt(LocalDateTime.now());
        publication.setVectorized(false);
        return publication;
    }

    @Override
    @Transactional(readOnly = true)
    public List<CustomizedPublicationDao.TagRecommendation> findRecommendedTags(
            String keywords, List<String> tagNames, int limit) {
        List<String> canonicalTagNames = tagNames == null
                ? null
                : tagNames.stream()
                        .map(TagTaxonomy::normalizeTagName)
                        .filter(name -> !name.isBlank())
                        .distinct()
                        .toList();
        return publicationDao.findRecommendedTags(keywords, canonicalTagNames, null, limit);
    }

    // ────────────────────────────────────────────────────────────────────────────────
    // Helpers
    // ────────────────────────────────────────────────────────────────────────────────

    /**
     * Resolves tag names via TagService (normalize → dedup → create if new)
     * and assigns them to the publication, replacing any previous tags.
     */
    private void assignTags(Publication publication, List<String> practiceTypes, List<String> tagNames) {
        assignTags(publication, practiceTypes, tagNames, null);
    }

    private void assignTags(Publication publication, List<String> practiceTypes, List<String> tagNames, Set<Tag> existingTags) {
        Set<String> canonicalTagNames;
        if (practiceTypes == null || practiceTypes.isEmpty()) {
            canonicalTagNames = TagTaxonomy.canonicalizeTags(tagNames);
        } else {
            Set<String> requiredPracticeTypes = existingTags == null
                    ? TagTaxonomy.requirePracticeTypes(practiceTypes, tagNames)
                    : TagTaxonomy.requirePracticeTypes(practiceTypes, tagNames, existingTags);
            canonicalTagNames = TagTaxonomy.canonicalizeTags(requiredPracticeTypes, tagNames);
        }
        Set<Tag> tags = new HashSet<>();
        for (String name : canonicalTagNames) {
            try {
                tags.add(tagService.resolveOrCreate(name));
            } catch (IllegalArgumentException ignored) {
                // skip blank/invalid names
            }
        }
        publication.setTags(tags);
    }

    private String blankToNull(String value) {
        if (value == null) {
            return null;
        }
        String trimmed = value.trim();
        return trimmed.isEmpty() ? null : trimmed;
    }

    private List<String> normalizeNames(List<String> values) {
        if (values == null) {
            return null;
        }
        return values.stream()
                .map(this::blankToNull)
                .filter(v -> v != null && !v.isBlank())
                .distinct()
                .toList();
    }

    private String buildCuratorName(User curator) {
        String first = curator.getFirstName() != null ? curator.getFirstName().trim() : "";
        String last = curator.getLastName() != null ? curator.getLastName().trim() : "";
        String full = (first + " " + last).trim();
        return full.isEmpty() ? curator.getUserName() : full;
    }

    private boolean isOwnerOrAdmin(Publication publication, User requester) {
        return requester.getRole() == User.RoleType.ADMIN
                || (publication.getUser() != null && publication.getUser().getId().equals(requester.getId()));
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
}
