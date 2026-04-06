package es.udc.bjjapp.backend.model.entities;

import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import jakarta.persistence.Query;

import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

public class CustomizedKnowledgeChunkDaoImpl implements CustomizedKnowledgeChunkDao {

    @PersistenceContext
    private EntityManager entityManager;

    /**
     * Hierarchical RAG retrieval:
     * 1. Hard pre-filter by exact category (WHERE — eliminates unrelated domains).
     * 2. Semantic ranking via pgvector cosine distance (ORDER BY <=>).
     *
     * The vector is never concatenated into the SQL string; it is always passed as a
     * named parameter and cast safely with CAST(:queryVector AS vector).
     */
    @Override
    public List<KnowledgeChunk> findSimilar(String category, float[] queryVector, int limit) {
        if (queryVector == null || queryVector.length == 0) {
            throw new IllegalArgumentException("queryVector must not be null or empty");
        }
        if (limit <= 0) {
            throw new IllegalArgumentException("limit must be positive");
        }

        String vectorLiteral = floatArrayToVectorLiteral(queryVector);

        // CRITICAL: vector passed as named parameter — never concatenated.
        // CAST(:queryVector AS vector) is the safe, pgvector-compatible binding form.
        String sql = "SELECT kc.id FROM knowledge_chunk kc " +
                "WHERE kc.category = :category " +
                "ORDER BY kc.embedding <=> CAST(:queryVector AS vector) " +
                "LIMIT :limit";

        Query nativeQuery = entityManager.createNativeQuery(sql);
        nativeQuery.setParameter("category", category);
        nativeQuery.setParameter("queryVector", vectorLiteral);
        nativeQuery.setParameter("limit", limit);

        @SuppressWarnings("unchecked")
        List<Number> ids = nativeQuery.getResultList();

        if (ids.isEmpty()) {
            return List.of();
        }

        List<Long> orderedIds = ids.stream().map(Number::longValue).toList();
        return findChunksByIdsInOrder(orderedIds);
    }

    // ────────────────────────────────────────────────────────────────────────────────
    // Helpers
    // ────────────────────────────────────────────────────────────────────────────────

    /**
     * Loads full {@link KnowledgeChunk} entities by their IDs and restores the
     * similarity order returned by the native query.
     */
    private List<KnowledgeChunk> findChunksByIdsInOrder(List<Long> orderedIds) {
        List<KnowledgeChunk> chunks = entityManager
                .createQuery(
                        "SELECT kc FROM KnowledgeChunk kc WHERE kc.id IN :ids",
                        KnowledgeChunk.class)
                .setParameter("ids", orderedIds)
                .getResultList();

        Map<Long, Integer> positions = new HashMap<>();
        for (int i = 0; i < orderedIds.size(); i++) {
            positions.put(orderedIds.get(i), i);
        }

        chunks.sort(Comparator.comparingInt(kc -> positions.getOrDefault(kc.getId(), Integer.MAX_VALUE)));
        return chunks;
    }

    /**
     * Converts a Java {@code float[]} to the pgvector literal format, e.g.:
     * {@code [0.1,0.23,-0.5,...]}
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
