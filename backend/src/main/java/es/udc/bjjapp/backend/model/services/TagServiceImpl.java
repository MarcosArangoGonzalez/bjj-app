package es.udc.bjjapp.backend.model.services;

import es.udc.bjjapp.backend.model.entities.Tag;
import es.udc.bjjapp.backend.model.entities.TagDao;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.util.Optional;

@Service
@Transactional
public class TagServiceImpl implements TagService {

    private static final Logger log = LoggerFactory.getLogger(TagServiceImpl.class);

    @Autowired
    private TagDao tagDao;

    @Override
    public Tag resolveOrCreate(String rawTagName) {
        String normalized = normalize(rawTagName);
        if (normalized.isEmpty()) {
            throw new IllegalArgumentException("Tag name is empty after normalization: '" + rawTagName + "'");
        }

        Optional<Tag> exact = tagDao.findByName(normalized);
        if (exact.isPresent()) return exact.get();

        Optional<Tag> similar = findSimilar(normalized);
        if (similar.isPresent()) {
            log.info("[TagService] Mapped '{}' → '{}' (similarity match)", normalized, similar.get().getName());
            return similar.get();
        }

        log.info("[TagService] New tag created from analysis: '{}'", normalized);
        return tagDao.save(new Tag(normalized));
    }

    @Override
    @Transactional(readOnly = true)
    public Optional<Tag> resolveExisting(String rawTagName) {
        String normalized = normalize(rawTagName);
        if (normalized.isEmpty()) return Optional.empty();

        Optional<Tag> exact = tagDao.findByName(normalized);
        if (exact.isPresent()) return exact;

        return findSimilar(normalized);
    }

    // ─────────────────────────────────────────────────────────────────────────
    // Helpers
    // ─────────────────────────────────────────────────────────────────────────

    /**
     * Canonical normalization — robust against variants and URL-injection:
     * <ul>
     *   <li>trim + lowercase</li>
     *   <li>spaces and hyphens → underscore</li>
     *   <li>remove everything except a-z, 0-9, _</li>
     *   <li>collapse consecutive underscores</li>
     * </ul>
     */
    private String normalize(String raw) {
        if (raw == null) return "";
        return raw.trim()
                  .toLowerCase()
                  .replaceAll("[\\s\\-]+", "_")
                  .replaceAll("[^a-z0-9_]", "")
                  .replaceAll("_{2,}", "_");
    }

    /**
     * Detects near-duplicate variants to prevent the vocabulary from splintering:
     * <ul>
     *   <li>Simple plural → singular: "sweeps" → "sweep"</li>
     *   <li>Singular → plural: "sweep" → "sweeps" (if the plural is in the DB)</li>
     *   <li>Without underscores: "arm_bar" input, "armbar" in DB</li>
     * </ul>
     * Note: the reverse direction (stripping underscores from DB names) would require
     * a full-table scan; it is covered sufficiently by Phase 1 enforcing snake_case
     * in TECHNIQUE_TAGS so the AI always emits canonical names.
     */
    private Optional<Tag> findSimilar(String normalized) {
        // Plural → singular
        if (normalized.endsWith("s") && normalized.length() > 3) {
            Optional<Tag> t = tagDao.findByName(normalized.substring(0, normalized.length() - 1));
            if (t.isPresent()) return t;
        }

        // Singular → plural
        Optional<Tag> plural = tagDao.findByName(normalized + "s");
        if (plural.isPresent()) return plural;

        // Without underscores: "arm_triangle" → "armtriangle" (in case DB has no-underscore variant)
        String noUnder = normalized.replace("_", "");
        if (!noUnder.equals(normalized)) {
            Optional<Tag> t = tagDao.findByName(noUnder);
            if (t.isPresent()) return t;
        }

        return Optional.empty();
    }
}
