package es.udc.bjjapp.backend.model.services;

import es.udc.bjjapp.backend.model.entities.CustomizedPublicationDao;
import es.udc.bjjapp.backend.model.entities.Publication;
import es.udc.bjjapp.backend.model.exceptions.InstanceNotFoundException;
import es.udc.bjjapp.backend.model.exceptions.PermissionException;
import java.util.List;

public interface PublicationService {

        /**
         * Crea una publicación para el usuario identificado por userId.
         */
        Publication createPublication(Long userId, String title, String description,
                        String videoUrl, List<String> tagNames)
                        throws InstanceNotFoundException;

        /**
         * Actualiza los datos de una publicación existente.
         * Solo el propietario puede editarla.
         */
        Publication updatePublication(Long userId, Long publicationId,
                        String title, String description, List<String> practiceTypes, List<String> tagNames,
                        String primaryTechnique, String primaryPosition, String language, List<String> athletes,
                        String instructor, String eventName, String academy, String levelTarget)
                        throws InstanceNotFoundException, PermissionException;

        /**
         * Elimina una publicación.
         * Solo el propietario (o un admin) puede borrarla.
         */
        void deletePublication(Long userId, Long publicationId)
                        throws InstanceNotFoundException, PermissionException;

        /**
         * Busca publicaciones con búsqueda híbrida.
         *
         * @param keywords          frase libre para buscar en título/descripción (puede
         *                          ser null)
         * @param tagNames          lista de tags para filtrar (puede ser null o vacía)
         * @param useSemanticSearch si true, genera un embedding de 'keywords' y ordena
         *                          por similitud semántica
         * @param page              número de página (0-indexed)
         * @param size              tamaño de página
         */
        Block<Publication> findPublications(String keywords, List<String> tagNames,
                        boolean useSemanticSearch, int page, int size);

        /**
         * Obtiene una publicación por su ID.
         */
        Publication findPublicationById(Long publicationId) throws InstanceNotFoundException;

        /**
         * Publica una publicación (la hace visible en el feed público).
         * Solo el propietario puede publicarla y debe estar en estado COMPLETED.
         */
        Publication publishPublication(Long userId, Long publicationId)
                        throws InstanceNotFoundException, PermissionException;

        /**
         * Manual RAG review performed by a PROFESSOR or ADMIN.
         * Review enables/disables eligibility for Chroma indexing.
         */
        Publication reviewPublicationForRag(Long reviewerUserId, Long publicationId, boolean ragEnabled)
                        throws InstanceNotFoundException, PermissionException;

        /**
         * Returns tags that co-occur with the given keywords and/or selected tags
         * in COMPLETED publications, ordered by frequency descending.
         * Already-selected tags are excluded from the result.
         *
         * @param keywords  free-text filter (may be null)
         * @param tagNames  already-selected tags (may be null or empty)
         * @param limit     maximum number of recommendations (capped internally)
         */
        List<CustomizedPublicationDao.TagRecommendation> findRecommendedTags(
                String keywords, List<String> tagNames, int limit);

}
