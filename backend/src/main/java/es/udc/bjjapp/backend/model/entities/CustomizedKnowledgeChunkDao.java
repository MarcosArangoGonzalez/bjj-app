package es.udc.bjjapp.backend.model.entities;

import java.util.List;

public interface CustomizedKnowledgeChunkDao {

    /**
     * Retrieves the most semantically similar {@link KnowledgeChunk}s for a given
     * category using pgvector cosine distance.
     *
     * <p>The search is hierarchical:
     * <ol>
     *   <li><b>Hard pre-filter</b> — {@code WHERE category = :category} eliminates
     *       unrelated domains before any vector arithmetic.</li>
     *   <li><b>Semantic ranking</b> — {@code ORDER BY embedding <=> CAST(:queryVector AS vector)}
     *       returns the closest chunks first (cosine distance, ascending).</li>
     * </ol>
     *
     * @param category    exact category name used as a hard pre-filter
     *                    (e.g. {@code "joint_lock"}, {@code "guard"})
     * @param queryVector the query embedding; must have exactly 384 dimensions
     * @param limit       maximum number of chunks to return
     * @return chunks ordered by ascending cosine distance (most similar first)
     */
    List<KnowledgeChunk> findSimilar(String category, float[] queryVector, int limit);
}
