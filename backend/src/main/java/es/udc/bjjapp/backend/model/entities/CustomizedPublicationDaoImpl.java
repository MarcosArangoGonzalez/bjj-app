package es.udc.bjjapp.backend.model.entities;

import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import jakarta.persistence.Query;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Slice;
import org.springframework.data.domain.SliceImpl;

import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.function.BiFunction;
import java.util.stream.Collectors;

public class CustomizedPublicationDaoImpl implements CustomizedPublicationDao {

    /**
     * Notas de rendimiento / tuning:
     * <p>
     * - Se asume que existen índices en BD acordes con estas consultas:
     * - Índice pgvector sobre {@code publication.embedding} para el operador
     * {@code <=>}.
     * - Índices sobre {@code publication.id}, {@code publicationtag.publicationid},
     * {@code publicationtag.tagid} y {@code tag.name}.
     * - Opcionalmente, índices GIN con {@code pg_trgm} sobre
     * {@code publication.title}
     * y {@code publication.description} para acelerar los {@code ILIKE} nativos.
     * - El tamaño del pool semántico para recomendación de tags es configurable
     * mediante
     * {@code search.semantic.pool-size}; aumentar este valor mejora la calidad
     * potencial de las recomendaciones a costa de más trabajo en BD.
     * - La rama semántica mantiene paginación por {@code OFFSET} porque la API
     * actual
     * expone {@code page}/{@code size}. Para tablas muy grandes conviene migrar a
     * keyset/cursor pagination y usar la distancia semántica como cursor.
     */
    private static final String AND = " AND ";
    private static final String WHERE = "WHERE ";
    private static final int DEFAULT_TAG_RECOMMENDATION_LIMIT = 12;
    private static final int MAX_TAG_RECOMMENDATION_LIMIT = 40;

    @PersistenceContext
    private EntityManager entityManager;

    @Value("${search.semantic.pool-size:250}")
    private int semanticTagRecommendationPool;

    private String[] getTokens(String keywords) {
        if (keywords == null || keywords.trim().isEmpty()) {
            return new String[0];
        }
        return keywords.trim().split("\\s+");
    }

    private boolean hasEmbedding(float[] embedding) {
        return embedding != null && embedding.length > 0;
    }

    private List<String> normalizeTagNames(List<String> tagNames) {
        if (tagNames == null || tagNames.isEmpty()) {
            return List.of();
        }

        return tagNames.stream()
                .filter(tagName -> tagName != null && !tagName.isBlank())
                .map(tagName -> tagName.trim().toLowerCase())
                .distinct()
                .collect(Collectors.toList());
    }

    @Override
    public Slice<Publication> find(String keywords, List<String> tagNames, float[] embedding, int page, int size) {

        List<String> normalizedTagNames = normalizeTagNames(tagNames);
        boolean hasTags = !normalizedTagNames.isEmpty();

        // ── RAMA SEMÁNTICA (native query con pgvector) ──────────────────────────────
        // Hibernate no entiende el operador <=>, así que usamos una native query.
        // Construimos la SQL a mano; los IDs resultantes se pasan a JPQL para
        // cargar las entidades con sus asociaciones correctamente.
        if (hasEmbedding(embedding)) {
            return findByEmbedding(keywords, normalizedTagNames, hasTags, embedding, page, size);
        }

        // ── RAMA RELACIONAL (JPQL puro) ─────────────────────────────────────────────
        return findByKeywordsAndTags(keywords, normalizedTagNames, hasTags, page, size);
    }

    // ────────────────────────────────────────────────────────────────────────────────
    // RAMA SEMÁNTICA
    // ────────────────────────────────────────────────────────────────────────────────
    private Slice<Publication> findByEmbedding(String keywords, List<String> tagNames,
            boolean hasTags, float[] embedding,
            int page, int size) {

        String[] tokens = getTokens(keywords);

        // Convertimos el float[] a la representación string de pgvector: [0.1,0.2,...]
        String vectorLiteral = floatArrayToVectorLiteral(embedding);

        String sql = buildSemanticSearchSql(tokens, tagNames, hasTags);
        Query nativeQuery = entityManager.createNativeQuery(sql);

        configureSemanticSearchQuery(nativeQuery, tokens, tagNames, hasTags, vectorLiteral, page, size);

        @SuppressWarnings("unchecked")
        List<Number> ids = nativeQuery.getResultList();
        return buildSlice(ids.stream().map(Number::longValue).toList(), page, size);
    }

    // ────────────────────────────────────────────────────────────────────────────────
    // RAMA RELACIONAL(Consulta JPQL)
    // ────────────────────────────────────────────────────────────────────────────────
    private Slice<Publication> findByKeywordsAndTags(String keywords, List<String> tagNames,
            boolean hasTags, int page, int size) {

        String[] tokens = getTokens(keywords);

        StringBuilder jpql = new StringBuilder("SELECT p.id FROM Publication p");

        if (hasTags) {
            jpql.append(" JOIN p.tags t");
        }

        List<String> conditions = new ArrayList<>();

        // Solo publicaciones COMPLETED y publicadas son visibles en búsquedas
        conditions.add("p.status = :completedStatus");
        conditions.add("p.published = TRUE");

        if (tokens.length > 0) {
            conditions.add(buildJpqlKeywordCondition("p", tokens));
        }

        if (hasTags) {
            conditions.add("t.name IN :tagNames");
        }

        jpql.append(" WHERE ").append(String.join(AND, conditions));

        if (hasTags) {
            // Filtramos publicaciones que tengan TODOS los tags solicitados
            jpql.append(" GROUP BY p.id, p.createdAt HAVING COUNT(DISTINCT t.id) = :tagCount");
        }

        jpql.append(" ORDER BY p.createdAt DESC");

        Query query = entityManager.createQuery(jpql.toString(), Long.class)
                .setFirstResult(page * size)
                .setMaxResults(size + 1);

        query.setParameter("completedStatus", Publication.PublicationStatus.COMPLETED);
        bindKeywordParameters(query, tokens);

        if (hasTags) {
            query.setParameter("tagNames", tagNames);
            query.setParameter("tagCount", (long) tagNames.size());
        }

        @SuppressWarnings("unchecked")
        List<Long> ids = query.getResultList();
        return buildSlice(ids, page, size);
    }

    // ────────────────────────────────────────────────────────────────────────────────
    // RECOMENDACIONES DE TAGS
    // ────────────────────────────────────────────────────────────────────────────────

    @Override
    @SuppressWarnings("unchecked")
    public List<TagRecommendation> findRecommendedTags(String keywords, List<String> selectedTagNames,
            float[] embedding,
            int limit) {

        List<String> normalizedSelectedTagNames = normalizeTagNames(selectedTagNames);
        boolean hasSelectedTags = !normalizedSelectedTagNames.isEmpty();
        boolean useSemanticRanking = hasEmbedding(embedding);
        String[] tokens = getTokens(keywords);
        int recommendationLimit = sanitizeRecommendationLimit(limit);

        String sql = buildTagRecommendationSql(tokens, normalizedSelectedTagNames, hasSelectedTags, useSemanticRanking);
        Query query = entityManager.createNativeQuery(sql);

        configureTagRecommendationQuery(query, tokens, normalizedSelectedTagNames, hasSelectedTags,
                useSemanticRanking, embedding, recommendationLimit);

        List<Object[]> rows = query.getResultList();
        return rows.stream()
                .map(row -> new TagRecommendation(
                        (String) row[0],
                        ((Number) row[1]).longValue(),
                        row[2] == null ? 0.0 : ((Number) row[2]).doubleValue()))
                .collect(Collectors.toList());
    }

    // ────────────────────────────────────────────────────────────────────────────────
    // Helpers de construcción de queries y filtros
    // ────────────────────────────────────────────────────────────────────────────────

    private String buildSemanticSearchSql(String[] tokens, List<String> tagNames, boolean hasTags) {
        StringBuilder sql = new StringBuilder("SELECT p.id FROM publication p ");

        if (hasTags) {
            sql.append("JOIN publicationtag pt ON pt.publicationid = p.id ")
                    .append("JOIN tag t ON t.id = pt.tagid ");
        }

        List<String> conditions = new ArrayList<>();

        // Solo publicaciones COMPLETED y publicadas son visibles en búsquedas
        conditions.add("p.status = 'COMPLETED'");
        conditions.add("p.published = TRUE");

        if (tokens.length > 0) {
            conditions.add(buildNativeKeywordCondition("p", tokens));
        }

        if (hasTags) {
            conditions.add(buildInClause("t.name", "tag", tagNames.size(), false));
        }

        sql.append(WHERE).append(String.join(AND, conditions)).append(" ");

        if (hasTags) {
            sql.append("GROUP BY p.id HAVING COUNT(DISTINCT t.id) = :tagCount ");
        }

        sql.append("ORDER BY ");
        if (hasTags) {
            sql.append("MIN(p.embedding <=> CAST(:queryVector AS vector)) ");
        } else {
            sql.append("p.embedding <=> CAST(:queryVector AS vector) ");
        }
        // page/size fuerza OFFSET; migrar a cursor/keyset cuando la API lo permita.
        sql.append("ASC LIMIT :limit OFFSET :offset");

        return sql.toString();
    }

    private void configureSemanticSearchQuery(Query nativeQuery, String[] tokens, List<String> tagNames,
            boolean hasTags, String vectorLiteral, int page, int size) {

        bindKeywordParameters(nativeQuery, tokens);

        if (hasTags) {
            bindListParameters(nativeQuery, "tag", tagNames);
            nativeQuery.setParameter("tagCount", (long) tagNames.size());
        }

        nativeQuery.setParameter("queryVector", vectorLiteral);
        nativeQuery.setParameter("limit", size + 1);
        nativeQuery.setParameter("offset", (long) (page * size));
    }

    private String buildTagRecommendationSql(String[] tokens, List<String> normalizedSelectedTagNames,
            boolean hasSelectedTags, boolean useSemanticRanking) {

        StringBuilder sql = new StringBuilder("WITH matched_publications AS (");

        if (useSemanticRanking && hasSelectedTags) {
            sql.append("SELECT p.id, MIN(p.embedding <=> CAST(:queryVector AS vector)) AS semantic_distance ")
                    .append("FROM publication p ");
        } else if (useSemanticRanking) {
            sql.append("SELECT p.id, (p.embedding <=> CAST(:queryVector AS vector)) AS semantic_distance ")
                    .append("FROM publication p ");
        } else {
            sql.append("SELECT p.id FROM publication p ");
        }

        if (hasSelectedTags) {
            sql.append("JOIN publicationtag spt ON spt.publicationid = p.id ")
                    .append("JOIN tag st ON st.id = spt.tagid ");
        }

        List<String> conditions = new ArrayList<>();

        // Solo publicaciones COMPLETED y publicadas participan en recomendaciones
        conditions.add("p.status = 'COMPLETED'");
        conditions.add("p.published = TRUE");

        if (tokens.length > 0) {
            conditions.add(buildNativeKeywordCondition("p", tokens));
        }

        if (hasSelectedTags) {
            conditions.add(buildInClause("st.name", "selectedTag", normalizedSelectedTagNames.size(), false));
        }

        sql.append(WHERE).append(String.join(AND, conditions)).append(" ");

        if (hasSelectedTags) {
            sql.append("GROUP BY p.id HAVING COUNT(DISTINCT st.id) = :selectedTagCount ");
        }

        if (useSemanticRanking) {
            sql.append("ORDER BY semantic_distance ASC LIMIT :semanticPoolSize ");
        }

        sql.append(") ")
                .append("SELECT t.name, COUNT(DISTINCT mp.id) AS support_count, ");

        if (useSemanticRanking) {
            sql.append("COALESCE(AVG(1 - mp.semantic_distance), 0) AS semantic_score ");
        } else {
            sql.append("0.0 AS semantic_score ");
        }

        sql.append("FROM matched_publications mp ")
                .append("JOIN publicationtag pt ON pt.publicationid = mp.id ")
                .append("JOIN tag t ON t.id = pt.tagid ");

        if (hasSelectedTags) {
            sql.append(WHERE)
                    .append(buildInClause("t.name", "excludedTag", normalizedSelectedTagNames.size(), true))
                    .append(" ");
        }

        sql.append("GROUP BY t.name ")
                .append("ORDER BY support_count DESC");

        if (useSemanticRanking) {
            sql.append(", semantic_score DESC");
        }

        sql.append(", t.name ASC ")
                .append("LIMIT :recommendationLimit");

        return sql.toString();
    }

    private void configureTagRecommendationQuery(Query query, String[] tokens,
            List<String> normalizedSelectedTagNames, boolean hasSelectedTags,
            boolean useSemanticRanking, float[] embedding, int recommendationLimit) {

        bindKeywordParameters(query, tokens);

        if (hasSelectedTags) {
            bindListParameters(query, "selectedTag", normalizedSelectedTagNames);
            bindListParameters(query, "excludedTag", normalizedSelectedTagNames);
            query.setParameter("selectedTagCount", (long) normalizedSelectedTagNames.size());
        }

        if (useSemanticRanking) {
            query.setParameter("queryVector", floatArrayToVectorLiteral(embedding));
            query.setParameter("semanticPoolSize", semanticTagRecommendationPool);
        }

        query.setParameter("recommendationLimit", recommendationLimit);
    }

    // ────────────────────────────────────────────────────────────────────────────────
    // Helpers de reutilización de condiciones y binding
    // ────────────────────────────────────────────────────────────────────────────────

    private String buildNativeKeywordCondition(String publicationAlias, String[] tokens) {
        return buildKeywordCondition(publicationAlias, tokens, (alias, index) -> "(" + alias + ".title ILIKE :kw"
                + index + " OR " + alias + ".description ILIKE :kw" + index + ")");
    }

    private String buildJpqlKeywordCondition(String publicationAlias, String[] tokens) {
        return buildKeywordCondition(publicationAlias, tokens, (alias, index) -> "(LOWER(" + alias + ".title) LIKE :kw"
                + index + " OR LOWER(" + alias + ".description) LIKE :kw" + index + ")");
    }

    private String buildKeywordCondition(String publicationAlias, String[] tokens,
            BiFunction<String, Integer, String> template) {
        List<String> conditions = new ArrayList<>(tokens.length);
        for (int i = 0; i < tokens.length; i++) {
            conditions.add(template.apply(publicationAlias, i));
        }
        return "(" + String.join(AND, conditions) + ")";
    }

    private String buildInClause(String columnName, String parameterPrefix, int valuesCount, boolean negated) {
        if (valuesCount <= 0) {
            throw new IllegalArgumentException(
                    "buildInClause requires at least one value; column=" + columnName);
        }

        StringBuilder inClause = new StringBuilder(columnName)
                .append(negated ? " NOT IN (" : " IN (");

        for (int i = 0; i < valuesCount; i++) {
            inClause.append(":").append(parameterPrefix).append(i);
            if (i < valuesCount - 1) {
                inClause.append(", ");
            }
        }

        inClause.append(")");
        return inClause.toString();
    }

    private void bindKeywordParameters(Query query, String[] tokens) {
        for (int i = 0; i < tokens.length; i++) {
            query.setParameter("kw" + i, "%" + tokens[i].toLowerCase() + "%");
        }
    }

    private void bindListParameters(Query query, String parameterPrefix, List<String> values) {
        for (int i = 0; i < values.size(); i++) {
            query.setParameter(parameterPrefix + i, values.get(i));
        }
    }

    private List<Publication> findPublicationsByIdsInOrder(List<Long> orderedIds) {
        List<Publication> publications = entityManager
                .createQuery(
                        "SELECT DISTINCT p FROM Publication p " +
                                "LEFT JOIN FETCH p.tags " +
                                "LEFT JOIN FETCH p.user " +
                                "WHERE p.id IN :ids",
                        Publication.class)
                .setParameter("ids", orderedIds)
                .getResultList();

        Map<Long, Integer> positions = new HashMap<>();
        for (int i = 0; i < orderedIds.size(); i++)
            positions.put(orderedIds.get(i), i);

        publications.sort(Comparator.comparingInt(p -> positions.getOrDefault(p.getId(), Integer.MAX_VALUE)));
        return publications;
    }

    private Slice<Publication> buildSlice(List<Long> ids, int page, int size) {
        boolean hasNext = ids.size() == (size + 1);
        List<Long> pageIds = hasNext ? ids.subList(0, size) : ids;
        if (pageIds.isEmpty()) {
            return new SliceImpl<>(List.of(), PageRequest.of(page, size), false);
        }
        return new SliceImpl<>(findPublicationsByIdsInOrder(pageIds), PageRequest.of(page, size), hasNext);
    }

    private int sanitizeRecommendationLimit(int limit) {
        if (limit <= 0) {
            return DEFAULT_TAG_RECOMMENDATION_LIMIT;
        }
        return Math.min(limit, MAX_TAG_RECOMMENDATION_LIMIT);
    }

    /**
     * Convierte un float[] al formato de vector literal de pgvector, p.ej.:
     * [0.1, 0.23, -0.5, ...]
     */
    private String floatArrayToVectorLiteral(float[] embedding) {
        String[] parts = new String[embedding.length];
        for (int i = 0; i < embedding.length; i++) {
            if (!Float.isFinite(embedding[i])) {
                throw new IllegalArgumentException(
                        "Embedding contains non-finite value at index " + i + ": " + embedding[i]);
            }
            parts[i] = String.valueOf(embedding[i]);
        }
        return "[" + String.join(",", parts) + "]";
    }
}
