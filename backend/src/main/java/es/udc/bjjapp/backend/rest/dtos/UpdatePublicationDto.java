package es.udc.bjjapp.backend.rest.dtos;

import java.util.List;

public class UpdatePublicationDto {

    private String title;
    private String description;
    private String practiceType;
    private List<String> practiceTypes;
    private List<String> tags;
    private String primaryTechnique;
    private String primaryPosition;
    private String language;
    private List<String> athletes;
    private String instructor;
    private String eventName;
    private String academy;
    private String levelTarget;

    public UpdatePublicationDto() {}

    public String getTitle() { return title; }
    public void setTitle(String title) { this.title = title; }

    public String getDescription() { return description; }
    public void setDescription(String description) { this.description = description; }

    public String getPracticeType() { return practiceType; }
    public void setPracticeType(String practiceType) { this.practiceType = practiceType; }

    public List<String> getPracticeTypes() { return practiceTypes; }
    public void setPracticeTypes(List<String> practiceTypes) { this.practiceTypes = practiceTypes; }

    public List<String> getTags() { return tags; }
    public void setTags(List<String> tags) { this.tags = tags; }

    public String getPrimaryTechnique() { return primaryTechnique; }
    public void setPrimaryTechnique(String primaryTechnique) { this.primaryTechnique = primaryTechnique; }

    public String getPrimaryPosition() { return primaryPosition; }
    public void setPrimaryPosition(String primaryPosition) { this.primaryPosition = primaryPosition; }

    public String getLanguage() { return language; }
    public void setLanguage(String language) { this.language = language; }

    public List<String> getAthletes() { return athletes; }
    public void setAthletes(List<String> athletes) { this.athletes = athletes; }

    public String getInstructor() { return instructor; }
    public void setInstructor(String instructor) { this.instructor = instructor; }

    public String getEventName() { return eventName; }
    public void setEventName(String eventName) { this.eventName = eventName; }

    public String getAcademy() { return academy; }
    public void setAcademy(String academy) { this.academy = academy; }

    public String getLevelTarget() { return levelTarget; }
    public void setLevelTarget(String levelTarget) { this.levelTarget = levelTarget; }
}
