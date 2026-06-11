package es.udc.bjjapp.backend.rest.dtos;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

import java.util.List;

public class CreatePublicationDto {

    @NotBlank
    @Size(max = 60)
    private String title;

    @NotBlank
    private String description;

    @NotBlank
    private String videoUrl;

    private String sourceType;

    private List<String> tags;
    private boolean canonicalDataset;
    private String datasetBatchId;
    private String treeId;
    private String treeName;
    private String treeType;
    private String treeSubtype;
    private List<String> treePathNames;
    private Double clipStartSeconds;
    private Double clipEndSeconds;
    private String primaryTechnique;
    private String primaryPosition;
    private String language;
    private String levelTarget;

    public CreatePublicationDto() {}

    public String getTitle() { return title; }
    public void setTitle(String title) { this.title = title; }

    public String getDescription() { return description; }
    public void setDescription(String description) { this.description = description; }

    public String getVideoUrl() { return videoUrl; }
    public void setVideoUrl(String videoUrl) { this.videoUrl = videoUrl; }

    public String getSourceType() { return sourceType; }
    public void setSourceType(String sourceType) { this.sourceType = sourceType; }

    public List<String> getTags() { return tags; }
    public void setTags(List<String> tags) { this.tags = tags; }

    public boolean isCanonicalDataset() { return canonicalDataset; }
    public void setCanonicalDataset(boolean canonicalDataset) { this.canonicalDataset = canonicalDataset; }

    public String getDatasetBatchId() { return datasetBatchId; }
    public void setDatasetBatchId(String datasetBatchId) { this.datasetBatchId = datasetBatchId; }

    public String getTreeId() { return treeId; }
    public void setTreeId(String treeId) { this.treeId = treeId; }

    public String getTreeName() { return treeName; }
    public void setTreeName(String treeName) { this.treeName = treeName; }

    public String getTreeType() { return treeType; }
    public void setTreeType(String treeType) { this.treeType = treeType; }

    public String getTreeSubtype() { return treeSubtype; }
    public void setTreeSubtype(String treeSubtype) { this.treeSubtype = treeSubtype; }

    public List<String> getTreePathNames() { return treePathNames; }
    public void setTreePathNames(List<String> treePathNames) { this.treePathNames = treePathNames; }

    public Double getClipStartSeconds() { return clipStartSeconds; }
    public void setClipStartSeconds(Double clipStartSeconds) { this.clipStartSeconds = clipStartSeconds; }

    public Double getClipEndSeconds() { return clipEndSeconds; }
    public void setClipEndSeconds(Double clipEndSeconds) { this.clipEndSeconds = clipEndSeconds; }

    public String getPrimaryTechnique() { return primaryTechnique; }
    public void setPrimaryTechnique(String primaryTechnique) { this.primaryTechnique = primaryTechnique; }

    public String getPrimaryPosition() { return primaryPosition; }
    public void setPrimaryPosition(String primaryPosition) { this.primaryPosition = primaryPosition; }

    public String getLanguage() { return language; }
    public void setLanguage(String language) { this.language = language; }

    public String getLevelTarget() { return levelTarget; }
    public void setLevelTarget(String levelTarget) { this.levelTarget = levelTarget; }
}
