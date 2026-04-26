package es.udc.bjjapp.backend.model.services;

import es.udc.bjjapp.backend.model.entities.Tag;

import java.util.Collection;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.stream.Collectors;

public final class TagTaxonomy {

    private static final Map<String, String> ALIASES = Map.ofEntries(
            Map.entry("no_gi", "nogi"),
            Map.entry("no_gi_", "nogi"),
            Map.entry("nogi_", "nogi"),
            Map.entry("rnc", "rear_naked_choke"),
            Map.entry("rear_naked", "rear_naked_choke"),
            Map.entry("rear_naked_choke_control", "rear_naked_choke"),
            Map.entry("sidecontrol", "side_control"),
            Map.entry("backcontrol", "back_control"),
            Map.entry("ankle_lock", "straight_foot_lock"),
            Map.entry("straight_ankle_lock", "straight_foot_lock")
    );

    private static final Set<String> PRACTICE_TYPES = Set.of("gi", "nogi");

    private TagTaxonomy() {
    }

    public static String normalizeTagName(String raw) {
        if (raw == null) {
            return "";
        }

        String normalized = raw.trim()
                .toLowerCase()
                .replaceAll("[\\s\\-]+", "_")
                .replaceAll("[^a-z0-9_]", "")
                .replaceAll("_{2,}", "_")
                .replaceAll("^_+|_+$", "");

        if (normalized.isEmpty()) {
            return "";
        }

        return ALIASES.getOrDefault(normalized, normalized);
    }

    public static Set<String> requirePracticeTypes(Collection<String> rawPracticeTypes, Collection<String> rawTagNames) {
        LinkedHashSet<String> practiceTypes = extractPracticeTypesFromNames(rawPracticeTypes);
        practiceTypes.addAll(extractPracticeTypesFromNames(rawTagNames));

        if (practiceTypes.isEmpty()) {
            throw new IllegalArgumentException("At least one practice type is required: 'gi' or 'nogi'");
        }

        return practiceTypes;
    }

    public static Set<String> requirePracticeTypes(Collection<String> rawPracticeTypes, Collection<String> rawTagNames, Collection<Tag> existingTags) {
        LinkedHashSet<String> practiceTypes = new LinkedHashSet<>();
        practiceTypes.addAll(extractPracticeTypesFromNames(rawPracticeTypes));
        practiceTypes.addAll(extractPracticeTypesFromNames(rawTagNames));

        if (!practiceTypes.isEmpty()) {
            return practiceTypes;
        }

        Collection<String> existingNames = existingTags == null
                ? List.of()
                : existingTags.stream().map(Tag::getName).collect(Collectors.toList());
        practiceTypes.addAll(extractPracticeTypesFromNames(existingNames));

        if (practiceTypes.isEmpty()) {
            throw new IllegalArgumentException("At least one practice type is required: 'gi' or 'nogi'");
        }

        return practiceTypes;
    }

    public static Set<String> canonicalizeTags(Collection<String> practiceTypes, Collection<String> rawTagNames) {
        LinkedHashSet<String> canonical = new LinkedHashSet<>();
        if (practiceTypes != null) {
            canonical.addAll(extractPracticeTypesFromNames(practiceTypes));
        }

        if (rawTagNames == null) {
            return canonical;
        }

        for (String rawTagName : rawTagNames) {
            String normalized = normalizeTagName(rawTagName);
            if (normalized.isEmpty()) {
                continue;
            }
            canonical.add(normalized);
        }

        return canonical;
    }

    public static Set<String> canonicalizeTags(Collection<String> rawTagNames) {
        LinkedHashSet<String> canonical = new LinkedHashSet<>();
        if (rawTagNames == null) {
            return canonical;
        }

        String foundPracticeType = "";
        for (String rawTagName : rawTagNames) {
            String normalized = normalizeTagName(rawTagName);
            if (normalized.isEmpty()) {
                continue;
            }
            canonical.add(normalized);
        }

        return canonical;
    }

    public static String extractPracticeType(Collection<Tag> tags) {
        List<String> practiceTypes = extractPracticeTypes(tags);
        return practiceTypes.isEmpty() ? null : practiceTypes.get(0);
    }

    public static List<String> extractPracticeTypes(Collection<Tag> tags) {
        if (tags == null) {
            return List.of();
        }
        return List.copyOf(extractPracticeTypesFromNames(tags.stream().map(Tag::getName).collect(Collectors.toList())));
    }

    private static LinkedHashSet<String> extractPracticeTypesFromNames(Collection<String> rawTagNames) {
        LinkedHashSet<String> found = new LinkedHashSet<>();
        if (rawTagNames == null) {
            return found;
        }

        for (String rawTagName : rawTagNames) {
            String normalized = normalizeTagName(rawTagName);
            if (PRACTICE_TYPES.contains(normalized)) {
                found.add(normalized);
            }
        }
        return found;
    }
}
