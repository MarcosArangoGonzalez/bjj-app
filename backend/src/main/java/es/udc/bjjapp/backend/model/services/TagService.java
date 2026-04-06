package es.udc.bjjapp.backend.model.services;

import es.udc.bjjapp.backend.model.entities.Tag;

import java.util.Optional;

public interface TagService {

    /**
     * Resolves a raw tag name to a canonical Tag entity.
     * <ol>
     *   <li>Normalizes the name (lowercase, underscores, no special chars).</li>
     *   <li>Returns an exact match from the tag table if found.</li>
     *   <li>Returns a similar existing tag to prevent near-duplicates
     *       (e.g. "sweeps" → "sweep").</li>
     *   <li>Creates and persists a new Tag when no match is found (dynamic vocabulary).</li>
     * </ol>
     *
     * @throws IllegalArgumentException if the name is null or empty after normalization
     */
    Tag resolveOrCreate(String rawTagName);

    /**
     * Like {@link #resolveOrCreate} but never creates a new tag.
     * Useful for search filters — we don't want to add tags just because a user searched.
     */
    Optional<Tag> resolveExisting(String rawTagName);
}
