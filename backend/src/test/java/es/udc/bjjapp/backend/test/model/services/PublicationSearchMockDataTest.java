package es.udc.bjjapp.backend.test.model.services;

import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;
import es.udc.bjjapp.backend.model.entities.*;
import es.udc.bjjapp.backend.model.entities.CustomizedPublicationDao.TagRecommendation;
import es.udc.bjjapp.backend.model.entities.Publication.PublicationStatus;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.data.domain.Slice;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.transaction.annotation.Transactional;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import java.io.InputStream;
import java.util.*;
import java.util.stream.Collectors;

import static org.assertj.core.api.Assertions.assertThat;

/**
 * Tests de búsqueda con mock data cargado desde {@code bjj_dataset.json}.
 * <p>
 * Usa {@code pgvector/pgvector:pg16} para soportar la rama semántica (operador
 * {@code <=>}).
 * Los embeddings son deterministas: un vector 384-dim con 1.0 en la posición de
 * la categoría.
 */
@SpringBootTest
@Testcontainers
@ActiveProfiles("test")
@Transactional
class PublicationSearchMockDataTest {

    // ── Contenedor Docker con pgvector ───────────────────────────────────────
    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres = new PostgreSQLContainer<>("pgvector/pgvector:pg16")
            .withDatabaseName("bjj_test")
            .withUsername("test")
            .withPassword("test")
            .withInitScript("init-pgvector.sql");

    @Autowired
    private PublicationDao publicationDao;

    @Autowired
    private TagDao tagDao;

    @Autowired
    private UserDao userDao;

    /** Cache para evitar queries repetidas a TagDao. */
    private static final Map<String, Tag> tagCache = new HashMap<>();

    /** Mapa de categoría → posición en el vector de 384 dimensiones. */
    private static final Map<String, Integer> CATEGORY_VECTOR_INDEX = Map.of(
            "Leg Locks", 0,
            "Arm Locks", 1,
            "Chokes", 2,
            "Sweeps", 3,
            "Takedowns", 4,
            "Guard Passes", 5);

    @BeforeEach
    void loadMockData() throws Exception {
        if (publicationDao.count() > 0)
            return;

        tagCache.clear();

        ObjectMapper mapper = new ObjectMapper();
        InputStream is = getClass().getResourceAsStream("/bjj_dataset.json");
        assertThat(is).as("bjj_dataset.json must exist in test resources").isNotNull();

        List<Map<String, Object>> dataset = mapper.readValue(is, new TypeReference<>() {
        });

        User user = new User("test_coach", "password", "Test", "Coach", "test@bjjapp.com", User.BeltType.WHITE);
        user.setRole(User.RoleType.USER);
        user = userDao.save(user);

        for (Map<String, Object> entry : dataset) {
            Publication pub = new Publication();
            pub.setTitle((String) entry.get("title"));
            pub.setDescription((String) entry.get("description"));
            pub.setVideoUrl((String) entry.get("videoUrl"));
            pub.setStatus(PublicationStatus.valueOf((String) entry.get("status")));
            pub.setUser(user);

            // Embedding determinista basado en la categoría
            String category = (String) entry.get("category");
            pub.setEmbedding(generateDeterministicVector(category));

            // Tags: buscar existente o crear nuevo (dedup via tagCache + findByName)
            @SuppressWarnings("unchecked")
            List<String> tagNames = (List<String>) entry.get("tags");
            Set<Tag> tags = new HashSet<>();
            for (String tagName : tagNames) {
                tags.add(findOrCreateTag(tagName));
            }
            pub.setTags(tags);

            publicationDao.save(pub);
        }
    }

    // ────────────────────────────────────────────────────────────────────────────
    // Helpers
    // ────────────────────────────────────────────────────────────────────────────

    private Tag findOrCreateTag(String rawName) {
        String normalized = rawName.trim().toLowerCase();
        Tag cached = tagCache.get(normalized);
        if (cached != null)
            return cached;

        Tag tag = tagDao.findByName(normalized)
                .orElseGet(() -> tagDao.save(new Tag(normalized)));
        tagCache.put(normalized, tag);
        return tag;
    }

    private float[] generateDeterministicVector(String category) {
        float[] vector = new float[384];
        Integer index = CATEGORY_VECTOR_INDEX.get(category);
        if (index != null) {
            vector[index] = 1.0f;
        } else {
            vector[383] = 1.0f;
        }
        return vector;
    }

    private List<String> titlesOf(Slice<Publication> result) {
        return result.getContent().stream()
                .map(Publication::getTitle)
                .collect(Collectors.toList());
    }

    private List<Long> idsOf(Slice<Publication> result) {
        return result.getContent().stream()
                .map(Publication::getId)
                .collect(Collectors.toList());
    }

    // ────────────────────────────────────────────────────────────────────────────
    // A. RAMA RELACIONAL (JPQL, sin embedding)
    // ────────────────────────────────────────────────────────────────────────────

    @Test
    void testA1_keywordInTitle_shouldFindArmbarPublications() {
        Slice<Publication> result = publicationDao.find("armbar", List.of(), null, 0, 20);

        List<String> titles = titlesOf(result);
        // Pubs 4 y 5 tienen "armbar" en título y están COMPLETED
        // Pub 6 tiene "armbar" pero está PROCESSING → excluida
        assertThat(titles).hasSize(2);
        assertThat(titles).anyMatch(t -> t.contains("Flying Armbar"));
        assertThat(titles).anyMatch(t -> t.contains("Mounted Armbar"));
        assertThat(titles).noneMatch(t -> t.contains("Ffion"));
    }

    @Test
    void testA2_keywordInDescription_shouldFindAshiGarami() {
        Slice<Publication> result = publicationDao.find("ashi garami", List.of(), null, 0, 20);

        List<String> titles = titlesOf(result);
        // Pubs 2 y 12 mencionan "ashi garami" en descripción
        assertThat(titles).hasSize(2);
        assertThat(titles).anyMatch(t -> t.contains("Gordon Ryan Outside Heel Hook"));
        assertThat(titles).anyMatch(t -> t.contains("John Danaher Ashi Garami Sweep"));
    }

    @Test
    void testA3_multiKeyword_shouldReturnCoyoteHalfGuard() {
        // "half" AND "guard" deben coincidir en título de pub 11
        Slice<Publication> result = publicationDao.find("half guard", List.of(), null, 0, 20);

        List<String> titles = titlesOf(result);
        assertThat(titles).anyMatch(t -> t.contains("Coyote Half Guard"));
    }

    @Test
    void testA4_singleTag_shouldFilterByChoke() {
        Slice<Publication> result = publicationDao.find(null, List.of("choke"), null, 0, 20);

        List<String> titles = titlesOf(result);
        // Pubs 7, 8, 9 tienen tag "choke"
        assertThat(titles).hasSize(3);
        assertThat(titles).anyMatch(t -> t.contains("Rear Naked Choke"));
        assertThat(titles).anyMatch(t -> t.contains("Cross Collar Choke"));
        assertThat(titles).anyMatch(t -> t.contains("Guillotine"));
    }

    @Test
    void testA5_multiTagAnd_shouldRequireAllTags() {
        Slice<Publication> result = publicationDao.find(null, List.of("leg_lock", "heel_hook"), null, 0, 20);

        List<String> titles = titlesOf(result);
        // Solo pubs 1 y 2 tienen AMBOS tags
        assertThat(titles).hasSize(2);
        assertThat(titles).anyMatch(t -> t.contains("Inside Heel Hook"));
        assertThat(titles).anyMatch(t -> t.contains("Outside Heel Hook"));
    }

    @Test
    void testA6_keywordAndTag_shouldCombineFilters() {
        Slice<Publication> result = publicationDao.find("gordon", List.of("nogi"), null, 0, 20);

        List<String> titles = titlesOf(result);
        // Gordon Ryan + nogi: pubs 2, 7, 15, 17
        assertThat(titles).hasSize(4);
        assertThat(titles).anyMatch(t -> t.contains("Outside Heel Hook"));
        assertThat(titles).anyMatch(t -> t.contains("Rear Naked Choke"));
        assertThat(titles).anyMatch(t -> t.contains("Body Lock Takedown"));
        assertThat(titles).anyMatch(t -> t.contains("Bodylock Pass"));
    }

    @Test
    void testA7_noFilters_shouldReturnAllCompleted() {
        Slice<Publication> result = publicationDao.find(null, List.of(), null, 0, 20);

        // 18 total - 1 PROCESSING (pub 6) = 17 COMPLETED
        assertThat(result.getContent()).hasSize(17);
        // Ninguna debe ser PROCESSING
        assertThat(result.getContent())
                .noneMatch(p -> p.getStatus() == PublicationStatus.PROCESSING);
    }

    @Test
    void testA8_pagination_shouldReturnSliceWithHasNext() {
        Slice<Publication> firstPage = publicationDao.find(null, List.of(), null, 0, 5);

        assertThat(firstPage.getContent()).hasSize(5);
        assertThat(firstPage.hasNext()).isTrue();

        Slice<Publication> secondPage = publicationDao.find(null, List.of(), null, 1, 5);
        assertThat(secondPage.getContent()).hasSize(5);
    }

    @Test
    void testA9_noResults_shouldReturnEmptySlice() {
        Slice<Publication> result = publicationDao.find("karate", List.of(), null, 0, 20);

        assertThat(result.getContent()).isEmpty();
        assertThat(result.hasNext()).isFalse();
    }

    // ────────────────────────────────────────────────────────────────────────────
    // STATUS FILTER
    // ────────────────────────────────────────────────────────────────────────────

    @Test
    void testSF_statusFilter_shouldExcludeProcessingVideos() {
        // Buscar por tag "armbar" — pubs 4, 5, 6 lo tienen, pero pub 6 está PROCESSING
        Slice<Publication> result = publicationDao.find(null, List.of("armbar"), null, 0, 20);

        List<String> titles = titlesOf(result);
        assertThat(titles).hasSize(2);
        assertThat(titles).noneMatch(t -> t.contains("Ffion Davies"));

        boolean hasProcessing = result.getContent().stream()
                .anyMatch(p -> p.getStatus() == PublicationStatus.PROCESSING);
        assertThat(hasProcessing).isFalse();
    }

    // ────────────────────────────────────────────────────────────────────────────
    // B. RAMA SEMÁNTICA (pgvector — con embedding)
    // ────────────────────────────────────────────────────────────────────────────

    @Test
    void testB1_semanticSearch_shouldReturnLegLocksFirst() {
        // Vector de query idéntico a "Leg Locks" → debe rank leg locks primero
        float[] queryVector = new float[384];
        queryVector[0] = 1.0f;

        Slice<Publication> result = publicationDao.find(null, List.of(), queryVector, 0, 20);

        assertThat(result.getContent()).isNotEmpty();
        // Las 3 primeras deben ser leg locks (pubs 1, 2, 3) + pub 12 que tiene leg_lock
        // tag y sweep vector
        String firstTitle = result.getContent().get(0).getTitle();
        assertThat(firstTitle).containsAnyOf("Heel Hook", "Aoki Lock");
    }

    @Test
    void testB2_semanticPlusTags_shouldFilterAndOrder() {
        // Vector cercano a "Chokes" + tag "nogi"
        float[] queryVector = new float[384];
        queryVector[2] = 1.0f;

        Slice<Publication> result = publicationDao.find(null, List.of("nogi"), queryVector, 0, 20);

        List<String> titles = titlesOf(result);
        // Solo pubs nogi, ordenadas por distancia al vector "Chokes"
        assertThat(titles).isNotEmpty();
        // La primera nogi+choke es pub 7 (Gordon RNC) o pub 9 (Marcelo Guillotine)
        assertThat(titles.get(0)).containsAnyOf("Rear Naked Choke", "Guillotine");
    }

    @Test
    void testB3_semanticPlusKeywordsAndTags_tripleFilter() {
        // Vector "Guard Passes" + keyword "gordon" + tag "nogi"
        float[] queryVector = new float[384];
        queryVector[5] = 1.0f;

        Slice<Publication> result = publicationDao.find("gordon", List.of("nogi"), queryVector, 0, 20);

        List<String> titles = titlesOf(result);
        // Gordon + nogi: pubs 2, 7, 15, 17 — ordenados por cercanía a "Guard Passes"
        assertThat(titles).hasSize(4);
        // Pub 17 (Bodylock Pass) debería estar primera (vector "Guard Passes")
        assertThat(titles.get(0)).contains("Bodylock Pass");
    }

    // ────────────────────────────────────────────────────────────────────────────
    // C. RECOMENDACIÓN DE TAGS
    // ────────────────────────────────────────────────────────────────────────────

    @Test
    void testC1_tagRecommendation_shouldExcludeSelectedTag() {
        List<TagRecommendation> recs = publicationDao.findRecommendedTags(
                null, List.of("choke"), null, 10);

        List<String> recNames = recs.stream().map(TagRecommendation::name).toList();

        // Tags co-ocurrentes con "choke": rnc, guillotine, high_elbow, nogi, gi, etc.
        assertThat(recNames).contains("nogi");
        assertThat(recNames).contains("gi");
        // Nunca recomienda el tag ya seleccionado
        assertThat(recNames).doesNotContain("choke");
    }

    @Test
    void testC2_tagRecommendationWithKeywords_shouldNarrowPool() {
        List<TagRecommendation> recs = publicationDao.findRecommendedTags(
                "gordon", List.of("nogi"), null, 10);

        List<String> recNames = recs.stream().map(TagRecommendation::name).toList();

        // Pool: pubs de Gordon con nogi (2, 7, 15, 17)
        // Excluye "nogi" (ya seleccionado)
        assertThat(recNames).doesNotContain("nogi");
        // Debe incluir tags de esas pubs: gordon_ryan, leg_lock, choke, takedown,
        // guard_pass, etc.
        assertThat(recNames).contains("gordon_ryan");
    }

    @Test
    void testC3_tagRecommendationLimit_shouldRespectMaxResults() {
        List<TagRecommendation> recs = publicationDao.findRecommendedTags(
                null, List.of("nogi"), null, 3);

        assertThat(recs).hasSizeLessThanOrEqualTo(3);
    }
}
