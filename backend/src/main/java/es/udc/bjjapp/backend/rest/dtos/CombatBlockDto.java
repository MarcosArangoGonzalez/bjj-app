package es.udc.bjjapp.backend.rest.dtos;

import com.fasterxml.jackson.annotation.JsonProperty;

public record CombatBlockDto(
    @JsonProperty("label")           String label,
    @JsonProperty("start")           Double start,
    @JsonProperty("end")             Double end,
    @JsonProperty("duration")        Double duration,
    @JsonProperty("peak_confidence") Double peakConfidence
) {}
