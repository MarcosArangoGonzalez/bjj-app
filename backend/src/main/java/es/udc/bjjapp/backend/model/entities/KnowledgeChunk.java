package es.udc.bjjapp.backend.model.entities;

import jakarta.persistence.*;

@Entity
@Table(name = "knowledge_chunk")
public class KnowledgeChunk {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    // Theoretical BJJ text (e.g., technique description, biomechanical rule)
    @Column(nullable = false, columnDefinition = "TEXT")
    private String content;

    // Hard pre-filter key: 'joint_lock', 'guard', 'takedown', 'sweep', etc.
    @Column(nullable = false, length = 60)
    private String category;

    // Semantic embedding — vector operations happen at the DB layer via pgvector.
    @Column(columnDefinition = "vector(384)")
    private float[] embedding;

    public KnowledgeChunk() {
    }

    public KnowledgeChunk(String content, String category, float[] embedding) {
        this.content = content;
        this.category = category;
        this.embedding = embedding;
    }

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getContent() {
        return content;
    }

    public void setContent(String content) {
        this.content = content;
    }

    public String getCategory() {
        return category;
    }

    public void setCategory(String category) {
        this.category = category;
    }

    public float[] getEmbedding() {
        return embedding;
    }

    public void setEmbedding(float[] embedding) {
        this.embedding = embedding;
    }
}
