package es.udc.bjjapp.backend.model.entities;

import org.springframework.data.domain.Slice;

import java.util.List;

public interface CustomizedPublicationDao {

    /**
     * Resultado de recomendación de tags para la UI.
     *
     * @param name          nombre del tag recomendado
     * @param supportCount  número de publicaciones del contexto actual que
     *                      contienen ese tag
     * @param semanticScore score adicional (0..1 aprox.) cuando se usa embedding;
     *                      en búsqueda relacional será 0
     */
    record TagRecommendation(String name, long supportCount, double semanticScore) {
    }

    /**
     * Búsqueda híbrida de publicaciones.
     *
     * @param keywords  palabras clave para buscar en título/descripción (puede ser
     *                  null)
     * @param tagNames  lista de nombres de tags por los que filtrar (puede ser null
     *                  o vacía)
     * @param embedding vector de búsqueda semántica generado por IA (puede ser
     *                  null)
     * @param page      número de página
     * @param size      tamaño de página
     */
    Slice<Publication> find(String keywords, List<String> tagNames, float[] embedding, int page, int size);

    /**
     * Recomienda tags relacionados con el contexto actual (keywords + tags
     * seleccionados), excluyendo los tags ya seleccionados.
     *
     * @param keywords         palabras clave para título/descripción (puede ser
     *                         null)
     * @param selectedTagNames tags que ya seleccionó el usuario (puede ser null o
     *                         vacío)
     * @param embedding        embedding opcional para reranking semántico
     * @param limit            máximo de recomendaciones
     */
    List<TagRecommendation> findRecommendedTags(String keywords, List<String> selectedTagNames, float[] embedding,
            int limit);

}
