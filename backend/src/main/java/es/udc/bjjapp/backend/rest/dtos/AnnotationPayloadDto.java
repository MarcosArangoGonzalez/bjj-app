package es.udc.bjjapp.backend.rest.dtos;

import java.util.List;

/**
 * The assembled 'super-prompt' payload ready to be sent to the LLM in Phase 4.
 * Combines the visual/geometric data from Python with RAG theory from the knowledge base.
 *
 * Structure:
 *   - Frame metadata (index, timestamp, detected class, confidence)
 *   - Joint angles computed by the Python geometry layer (symbolic layer)
 *   - RAG context: top-K knowledge chunks retrieved semantically for the detected class
 */
public class AnnotationPayloadDto {

    private Long publicationId;
    private Integer frameIndex;
    private Double timestampSeconds;
    private String detectedClass;
    private Double confidence;
    private JointAnglesDto jointAngles;

    /** Top-K theoretical BJJ knowledge chunks retrieved via semantic RAG search. */
    private List<RagChunkDto> ragContext;

    public AnnotationPayloadDto() {}

    // --- Nested DTO for RAG context items ---

    public static class RagChunkDto {
        private Long id;
        private String category;
        private String content;

        public RagChunkDto() {}

        public RagChunkDto(Long id, String category, String content) {
            this.id = id;
            this.category = category;
            this.content = content;
        }

        public Long getId() { return id; }
        public void setId(Long id) { this.id = id; }

        public String getCategory() { return category; }
        public void setCategory(String category) { this.category = category; }

        public String getContent() { return content; }
        public void setContent(String content) { this.content = content; }
    }

    // --- Getters / Setters ---

    public Long getPublicationId() { return publicationId; }
    public void setPublicationId(Long publicationId) { this.publicationId = publicationId; }

    public Integer getFrameIndex() { return frameIndex; }
    public void setFrameIndex(Integer frameIndex) { this.frameIndex = frameIndex; }

    public Double getTimestampSeconds() { return timestampSeconds; }
    public void setTimestampSeconds(Double timestampSeconds) { this.timestampSeconds = timestampSeconds; }

    public String getDetectedClass() { return detectedClass; }
    public void setDetectedClass(String detectedClass) { this.detectedClass = detectedClass; }

    public Double getConfidence() { return confidence; }
    public void setConfidence(Double confidence) { this.confidence = confidence; }

    public JointAnglesDto getJointAngles() { return jointAngles; }
    public void setJointAngles(JointAnglesDto jointAngles) { this.jointAngles = jointAngles; }

    public List<RagChunkDto> getRagContext() { return ragContext; }
    public void setRagContext(List<RagChunkDto> ragContext) { this.ragContext = ragContext; }
}
