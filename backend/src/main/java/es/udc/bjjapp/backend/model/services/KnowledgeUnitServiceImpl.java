package es.udc.bjjapp.backend.model.services;

import es.udc.bjjapp.backend.model.entities.KnowledgeUnit;
import es.udc.bjjapp.backend.model.entities.KnowledgeUnitDao;
import es.udc.bjjapp.backend.model.entities.Publication;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

@Service
@Transactional
public class KnowledgeUnitServiceImpl implements KnowledgeUnitService {

    private static final String EMBEDDING_VERSION = "all-MiniLM-L6-v2:v1";
    private static final String METADATA_VERSION = "v1";

    @Autowired
    private KnowledgeUnitDao knowledgeUnitDao;

    @Override
    public List<KnowledgeUnit> regenerateForPublication(Publication publication) {
        knowledgeUnitDao.deleteByPublication_Id(publication.getId());
        List<KnowledgeUnit> units = new ArrayList<>();
        units.add(buildSummaryUnit(publication));
        units.addAll(buildVideoSegmentUnits(publication));
        return knowledgeUnitDao.saveAll(units);
    }

    private KnowledgeUnit buildSummaryUnit(Publication publication) {
        Long pubId = publication.getId();
        List<Map<String, Object>> story = publication.getCombatStory() != null
                ? publication.getCombatStory()
                : List.of();
        List<String> tagNames = publication.getTags() == null
                ? List.of()
                : publication.getTags().stream().map(t -> t.getName()).sorted().toList();

        String content = String.join("\n",
                "Tipo: PUBLICATION_SUMMARY",
                "Título: " + nullToEmpty(publication.getTitle()),
                "Técnica principal: " + nullToEmpty(primaryTechnique(publication)),
                "Posición principal: " + nullToEmpty(publication.getPrimaryPosition()),
                "Árbol técnico: " + nullToEmpty(publication.getTreeName()),
                "Tags: " + String.join(", ", tagNames),
                "Fuente de conocimiento: campos revisados manualmente",
                "Descripción: " + nullToEmpty(publication.getDescription()));

        Map<String, Object> metadata = new LinkedHashMap<>();
        metadata.put("knowledge_unit_id", "ku:publication:" + pubId + ":summary");
        metadata.put("unit_type", "PUBLICATION_SUMMARY");
        metadata.put("document_type", "master");
        metadata.put("source_type", sourceType(publication));
        metadata.put("publication_id", String.valueOf(pubId));
        metadata.put("title", publication.getTitle());
        metadata.put("status", publication.getStatus() != null ? publication.getStatus().name() : null);
        metadata.put("primary_detected_class", publication.getPrimaryDetectedClass());
        metadata.put("primary_technique", publication.getPrimaryTechnique());
        metadata.put("primary_position", publication.getPrimaryPosition());
        metadata.put("technique", primaryTechnique(publication));
        metadata.put("position", publication.getPrimaryPosition());
        metadata.put("category", "publication");
        metadata.put("tag_names", String.join(", ", tagNames));
        metadata.put("knowledge_source", "manual_reviewed_publication_fields");
        metadata.put("has_combat_story", !story.isEmpty());
        metadata.put("combat_story_blocks", story.size());
        metadata.put("created_at", publication.getCreatedAt() != null ? publication.getCreatedAt().toString() : "");
        metadata.put("curated", publication.isCurated());
        metadata.put("canonical_dataset", publication.isCanonicalDataset());
        metadata.put("dataset_batch_id", publication.getDatasetBatchId());
        metadata.put("tree_id", publication.getTreeId());
        metadata.put("tree_name", publication.getTreeName());
        metadata.put("tree_type", publication.getTreeType());
        metadata.put("tree_subtype", publication.getTreeSubtype());
        metadata.put("tree_path_names", publication.getTreePathNames());
        metadata.put("clip_start_seconds", publication.getClipStartSeconds());
        metadata.put("clip_end_seconds", publication.getClipEndSeconds());
        metadata.put("rag_reviewed", publication.isRagReviewed());
        metadata.put("rag_enabled", publication.isRagEnabled());
        metadata.put("metadata_version", METADATA_VERSION);
        metadata.put("embedding_version", EMBEDDING_VERSION);

        return new KnowledgeUnit(
                "ku:publication:" + pubId + ":summary",
                publication,
                KnowledgeUnit.UnitType.PUBLICATION_SUMMARY,
                sourceType(publication),
                content,
                metadata,
                EMBEDDING_VERSION,
                METADATA_VERSION);
    }

    private List<KnowledgeUnit> buildVideoSegmentUnits(Publication publication) {
        List<Map<String, Object>> story = publication.getCombatStory() != null
                ? publication.getCombatStory()
                : List.of();
        List<String> trustedTerms = trustedTerms(publication);
        List<KnowledgeUnit> units = new ArrayList<>();
        for (int index = 0; index < story.size(); index++) {
            Map<String, Object> block = story.get(index);
            if (block == null) {
                continue;
            }

            double start = numberAsDouble(firstNonNull(block.get("start_timestamp"), block.get("start")), 0.0);
            double duration = numberAsDouble(block.get("duration"), 0.0);
            int startMs = (int) Math.round(start * 1000);
            int endMs = startMs + (int) Math.round(duration * 1000);
            String rawCategory = stringValue(block.get("category"));
            String rawTechnique = firstText(block.get("technique"), block.get("label"));
            if (!isTrustedStoryBlock(rawTechnique, rawCategory, trustedTerms)) {
                continue;
            }
            String status = stringValue(block.get("status"));
            String description = stringValue(block.get("description"));
            List<String> visuals = visuals(block.get("visuals"));
            Object confidence = block.get("confidence");
            String contextPrev = contextFor(index > 0 ? story.get(index - 1) : null);
            String contextNext = contextFor(index + 1 < story.size() ? story.get(index + 1) : null);
            String kuId = "ku:video:" + publication.getId() + ":block:" + startMs + "-" + endMs + ":" + index;

            String content = String.join("\n",
                    "Tipo: VIDEO_SEGMENT",
                    "Título: " + nullToEmpty(publication.getTitle()),
                    "Categoría: " + rawCategory,
                    "Técnica: " + rawTechnique,
                    "Estado: " + status,
                    "Descripción: " + description,
                    "Visuales: " + String.join(", ", visuals),
                    "Feedback: " + stringValue(block.get("feedback")),
                    "Confianza: " + stringValue(confidence),
                    "Inicio: " + start + "s",
                    "Duración: " + duration + "s",
                    "Contexto anterior: " + contextPrev,
                    "Contexto posterior: " + contextNext);

            Map<String, Object> metadata = new LinkedHashMap<>();
            metadata.put("knowledge_unit_id", kuId);
            metadata.put("unit_type", "VIDEO_SEGMENT");
            metadata.put("document_type", "block");
            metadata.put("source_type", "video");
            metadata.put("publication_id", String.valueOf(publication.getId()));
            metadata.put("title", publication.getTitle());
            metadata.put("block_index", index);
            metadata.put("category", normalize(rawCategory));
            metadata.put("technique", normalize(rawTechnique));
            metadata.put("raw_category", rawCategory);
            metadata.put("raw_technique", rawTechnique);
            metadata.put("status", status);
            metadata.put("description", description);
            metadata.put("visuals", visuals);
            metadata.put("feedback", stringValue(block.get("feedback")));
            metadata.put("confidence", confidence);
            metadata.put("primary_detected_class", publication.getPrimaryDetectedClass());
            metadata.put("primary_technique", publication.getPrimaryTechnique());
            metadata.put("primary_position", publication.getPrimaryPosition());
            metadata.put("knowledge_source", "poc_story_aligned_with_manual_tags");
            metadata.put("canonical_dataset", publication.isCanonicalDataset());
            metadata.put("dataset_batch_id", publication.getDatasetBatchId());
            metadata.put("tree_id", publication.getTreeId());
            metadata.put("tree_name", publication.getTreeName());
            metadata.put("tree_type", publication.getTreeType());
            metadata.put("tree_subtype", publication.getTreeSubtype());
            metadata.put("tree_path_names", publication.getTreePathNames());
            metadata.put("clip_start_seconds", publication.getClipStartSeconds());
            metadata.put("clip_end_seconds", publication.getClipEndSeconds());
            metadata.put("start_ms", startMs);
            metadata.put("end_ms", endMs);
            metadata.put("start_timestamp", start);
            metadata.put("duration", duration);
            metadata.put("context_prev", contextPrev);
            metadata.put("context_next", contextNext);
            metadata.put("rag_reviewed", publication.isRagReviewed());
            metadata.put("rag_enabled", publication.isRagEnabled());
            metadata.put("metadata_version", METADATA_VERSION);
            metadata.put("embedding_version", EMBEDDING_VERSION);

            units.add(new KnowledgeUnit(
                    kuId,
                    publication,
                    KnowledgeUnit.UnitType.VIDEO_SEGMENT,
                    "video",
                    content,
                    metadata,
                    EMBEDDING_VERSION,
                    METADATA_VERSION));
        }
        return units;
    }

    private String summarizeStory(List<Map<String, Object>> story) {
        List<String> parts = new ArrayList<>();
        for (Map<String, Object> block : story) {
            if (block == null) {
                continue;
            }
            String start = stringValue(firstNonNull(block.get("start_timestamp"), block.get("start")));
            String category = stringValue(block.get("category"));
            String technique = firstText(block.get("technique"), block.get("label"));
            String status = stringValue(block.get("status"));
            String value = String.join(" ", List.of(category, technique, status)).trim();
            if (!value.isBlank()) {
                parts.add(start + "s: " + value);
            }
        }
        return String.join(" | ", parts);
    }

    private String contextFor(Map<String, Object> block) {
        if (block == null) {
            return "";
        }
        return (stringValue(block.get("category")) + " " + firstText(block.get("technique"), block.get("label"))).trim();
    }

    private List<String> visuals(Object raw) {
        if (raw instanceof List<?> list) {
            return list.stream().map(this::stringValue).filter(v -> !v.isBlank()).toList();
        }
        String value = stringValue(raw);
        if (value.isBlank()) {
            return List.of();
        }
        return Arrays.stream(value.split(",")).map(String::trim).filter(v -> !v.isBlank()).toList();
    }

    private String sourceType(Publication publication) {
        return publication.getSourceType() != null && !publication.getSourceType().isBlank()
                ? publication.getSourceType()
                : "publication";
    }

    private String primaryTechnique(Publication publication) {
        if (publication.getPrimaryTechnique() != null && !publication.getPrimaryTechnique().isBlank()) {
            return publication.getPrimaryTechnique();
        }
        if (publication.getTreeName() != null && !publication.getTreeName().isBlank()) {
            return publication.getTreeName();
        }
        if (publication.getTreeId() != null && !publication.getTreeId().isBlank()) {
            return publication.getTreeId();
        }
        return publication.getPrimaryDetectedClass();
    }

    private List<String> trustedTerms(Publication publication) {
        List<String> values = new ArrayList<>();
        values.add(publication.getPrimaryTechnique());
        values.add(publication.getPrimaryPosition());
        values.add(publication.getTreeId());
        values.add(publication.getTreeName());
        values.add(publication.getTreeType());
        values.add(publication.getTreeSubtype());
        if (publication.getTreePathNames() != null) {
            values.addAll(publication.getTreePathNames());
        }
        if (publication.getTags() != null) {
            publication.getTags().forEach(tag -> values.add(tag.getName()));
        }
        return values.stream()
                .map(this::normalize)
                .filter(value -> !value.isBlank())
                .distinct()
                .toList();
    }

    private boolean isTrustedStoryBlock(String rawTechnique, String rawCategory, List<String> trustedTerms) {
        String technique = normalize(rawTechnique);
        String category = normalize(rawCategory);
        if (technique.isBlank() && category.isBlank()) {
            return false;
        }
        if (trustedTerms.contains(technique) || trustedTerms.contains(category)) {
            return true;
        }
        return trustedTerms.stream().anyMatch(term ->
                term.length() >= 4
                        && ((!technique.isBlank() && (technique.contains(term) || term.contains(technique)))
                        || (!category.isBlank() && (category.contains(term) || term.contains(category)))));
    }

    private Object firstNonNull(Object first, Object second) {
        return first != null ? first : second;
    }

    private String firstText(Object first, Object second) {
        String value = stringValue(first);
        return value.isBlank() ? stringValue(second) : value;
    }

    private String stringValue(Object value) {
        return value == null ? "" : String.valueOf(value);
    }

    private String nullToEmpty(String value) {
        return value == null ? "" : value;
    }

    private double numberAsDouble(Object value, double fallback) {
        if (value instanceof Number number) {
            return number.doubleValue();
        }
        try {
            return Double.parseDouble(stringValue(value));
        } catch (Exception ignored) {
            return fallback;
        }
    }

    private String normalize(String value) {
        return value == null ? "" : value.trim().toLowerCase().replace(' ', '_');
    }
}
