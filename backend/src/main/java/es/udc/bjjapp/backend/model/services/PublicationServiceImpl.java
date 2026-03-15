package es.udc.bjjapp.backend.model.services;

import es.udc.bjjapp.backend.model.entities.*;
import es.udc.bjjapp.backend.model.exceptions.InstanceNotFoundException;
import es.udc.bjjapp.backend.model.exceptions.PermissionException;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.data.domain.Slice;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.util.HashSet;
import java.util.List;
import java.util.Set;

@Service
@Transactional
public class PublicationServiceImpl implements PublicationService {

    @Autowired
    private PublicationDao publicationDao;

    @Autowired
    private TagDao tagDao;

    @Autowired
    private PermissionChecker permissionChecker;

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

        assignTags(publication, tagNames);

        return publicationDao.save(publication);
    }

    @Override
    public Publication updatePublication(Long userId, Long publicationId,
            String title, String description, List<String> tagNames)
            throws InstanceNotFoundException, PermissionException {

        permissionChecker.checkUser(userId);

        Publication publication = publicationDao.findById(publicationId)
                .orElseThrow(() -> new InstanceNotFoundException("Publication", publicationId));

        // Solo el propietario puede editar
        if (!publication.getUser().getId().equals(userId)) {
            throw new PermissionException();
        }

        publication.setTitle(title);
        publication.setDescription(description);

        // Reemplazamos los tags completamente
        publication.getTags().clear();
        assignTags(publication, tagNames);

        return publication; // @Transactional persiste el cambio automáticamente
    }

    @Override
    public void deletePublication(Long userId, Long publicationId)
            throws InstanceNotFoundException, PermissionException {

        permissionChecker.checkUser(userId);

        Publication publication = publicationDao.findById(publicationId)
                .orElseThrow(() -> new InstanceNotFoundException("Publication", publicationId));

        if (!publication.getUser().getId().equals(userId)) {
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

        float[] embedding = null;

        if (useSemanticSearch && keywords != null && !keywords.trim().isEmpty()) {
            // TODO: integrar aquí el cliente HTTP que llame al microservicio Python
            // para generar el embedding de 'keywords'.
            // embedding = embeddingClient.generateEmbedding(keywords);
            //
            // Por ahora, si se solicita búsqueda semántica sin cliente configurado
            // caemos en la búsqueda textual normal (embedding = null).
        }

        Slice<Publication> slice = publicationDao.find(keywords, tagNames, embedding, page, size);

        return new Block<>(slice.getContent(), slice.hasNext());
    }

    @Override
    @Transactional(readOnly = true)
    public Publication findPublicationById(Long publicationId) throws InstanceNotFoundException {
        return publicationDao.findById(publicationId)
                .orElseThrow(() -> new InstanceNotFoundException("Publication", publicationId));
    }

    // ────────────────────────────────────────────────────────────────────────────────
    // Helpers
    // ────────────────────────────────────────────────────────────────────────────────

    /**
     * Resuelve los tagNames: para cada nombre, reutiliza el Tag existente en la DB
     * o crea uno nuevo (gracias al CascadeType.PERSIST en Publication.tags).
     */
    private void assignTags(Publication publication, List<String> tagNames) {
        if (tagNames == null || tagNames.isEmpty())
            return;

        Set<Tag> tags = new HashSet<>();
        for (String name : tagNames) {
            // findByName para no generar duplicados en la tabla tag
            Tag tag = tagDao.findByName(name.trim().toLowerCase())
                    .orElseGet(() -> new Tag(name.trim().toLowerCase()));
            tags.add(tag);
        }
        publication.setTags(tags);
    }
}
