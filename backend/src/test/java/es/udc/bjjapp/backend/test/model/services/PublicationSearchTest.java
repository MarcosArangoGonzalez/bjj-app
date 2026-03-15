package es.udc.bjjapp.backend.test.model.services;

import es.udc.bjjapp.backend.model.entities.CustomizedPublicationDao.TagRecommendation;
import es.udc.bjjapp.backend.model.entities.Publication;
import es.udc.bjjapp.backend.model.entities.Publication.PublicationStatus;
import es.udc.bjjapp.backend.model.entities.PublicationDao;
import es.udc.bjjapp.backend.model.entities.Tag;
import es.udc.bjjapp.backend.model.entities.TagDao;
import es.udc.bjjapp.backend.model.entities.User;
import es.udc.bjjapp.backend.model.entities.UserDao;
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

import java.util.HashSet;
import java.util.List;
import java.util.Optional;
import java.util.Set;
import java.util.stream.Collectors;

import static org.junit.jupiter.api.Assertions.*;

@SpringBootTest
@Testcontainers
@ActiveProfiles("test")
@Transactional
class PublicationSearchTest {

        @Container
        @ServiceConnection
        static PostgreSQLContainer<?> postgres = new PostgreSQLContainer<>("pgvector/pgvector:pg16")
                        .withInitScript("init-pgvector.sql");

        @Autowired
        private PublicationDao publicationDao;

        @Autowired
        private TagDao tagDao;

        @Autowired
        private UserDao userDao;

        private User createAndPersistUser(String userName) {
                User user = new User(userName, "password", "firstName", "lastName", userName + "@example.com",
                                User.BeltType.WHITE);
                user.setRole(User.RoleType.USER);
                return userDao.save(user);
        }

        private Tag findOrCreateTag(String rawName) {
                String normalized = rawName.trim().toLowerCase();
                Optional<Tag> existing = tagDao.findByName(normalized);
                return existing.orElseGet(() -> tagDao.save(new Tag(normalized)));
        }

        private Publication createPublication(User user, String title, String description, String videoUrl,
                        String... tagNames) {

                Publication publication = new Publication(title, description, videoUrl, PublicationStatus.COMPLETED,
                                user);

                Set<Tag> tags = new HashSet<>();
                for (String tagName : tagNames) {
                        tags.add(findOrCreateTag(tagName));
                }
                publication.setTags(tags);

                return publicationDao.save(publication);
        }

        // ────────────────────────────────────────────────────────────────────────────────
        // Búsqueda sin embedding
        // ────────────────────────────────────────────────────────────────────────────────

        @Test
        public void testFindByKeywordsWithoutEmbedding() {

                User user = createAndPersistUser("user_keywords");

                Publication first = createPublication(user,
                                "Basic armbar from guard",
                                "Step by step armbar setup.",
                                "url1",
                                "armbar");

                Publication second = createPublication(user,
                                "Triangle choke counter",
                                "Armbar counter and triangle options.",
                                "url2",
                                "triangle");

                Slice<Publication> result = publicationDao.find("armbar", List.of(), null, 0, 10);

                List<Publication> publications = result.getContent();

                assertEquals(2, publications.size());
                // Orden por createdAt DESC, así que la segunda publicación debería ir primero.
                assertEquals(second.getId(), publications.get(0).getId());
                assertEquals(first.getId(), publications.get(1).getId());
        }

        @Test
        public void testFindByTagsWithoutEmbeddingRequiresAllTags() {

                User user = createAndPersistUser("user_tags");

                Publication onlyArmbar = createPublication(user,
                                "Armbar details",
                                "Fine tuning the armbar.",
                                "url1",
                                "armbar");

                Publication onlyTriangle = createPublication(user,
                                "Triangle choke details",
                                "Fine tuning the triangle.",
                                "url2",
                                "triangle");

                Publication armbarAndTriangle = createPublication(user,
                                "Armbar to triangle chain",
                                "Transition from armbar to triangle.",
                                "url3",
                                "armbar", "triangle");

                Slice<Publication> result = publicationDao.find(null, List.of("armbar", "triangle"), null, 0, 10);

                List<Long> ids = result.getContent().stream().map(Publication::getId).collect(Collectors.toList());

                assertTrue(ids.contains(armbarAndTriangle.getId()));
                assertFalse(ids.contains(onlyArmbar.getId()));
                assertFalse(ids.contains(onlyTriangle.getId()));
        }

        // ────────────────────────────────────────────────────────────────────────────────
        // Búsqueda con embedding
        // ────────────────────────────────────────────────────────────────────────────────

        @Test
        public void testFindWithEmbeddingUsesSemanticOrdering() {

                User user = createAndPersistUser("user_semantic");

                Publication closer = createPublication(user,
                                "Deep half guard sweep",
                                "Entry to deep half guard.",
                                "url1",
                                "guard");

                Publication farther = createPublication(user,
                                "Standing guard break",
                                "Breaking closed guard from standing.",
                                "url2",
                                "guard");

                // Embeddings de 384 dimensiones (requerido por vector(384))
                float[] closerEmb = new float[384];
                closerEmb[0] = 1.0f;
                closer.setEmbedding(closerEmb);

                float[] fartherEmb = new float[384];
                fartherEmb[100] = 1.0f;
                farther.setEmbedding(fartherEmb);

                publicationDao.save(closer);
                publicationDao.save(farther);

                float[] queryEmbedding = new float[384];
                queryEmbedding[0] = 1.0f;

                Slice<Publication> result = publicationDao.find("guard", List.of("guard"), queryEmbedding, 0, 10);

                List<Publication> publications = result.getContent();
                assertEquals(2, publications.size());
                // La publicación con embedding más cercano al query debe ir primero.
                assertEquals(closer.getId(), publications.get(0).getId());
        }

        // ────────────────────────────────────────────────────────────────────────────────
        // Recomendación de tags
        // ────────────────────────────────────────────────────────────────────────────────

        @Test
        public void testRecommendedTagsWithoutEmbeddingUsesCooccurrence() {

                User user = createAndPersistUser("user_reco_plain");

                // Publicaciones con tag "guard" que co-ocurren con otros tags.
                createPublication(user,
                                "Basic guard retention",
                                "Keep closed guard.",
                                "url1",
                                "guard", "fundamentals");

                createPublication(user,
                                "Attacks from closed guard",
                                "Armbar and triangle from guard.",
                                "url2",
                                "guard", "armbar", "triangle");

                createPublication(user,
                                "Side control attacks",
                                "Kimura and americana from side control.",
                                "url3",
                                "sidecontrol", "kimura");

                List<TagRecommendation> recommendations = publicationDao.findRecommendedTags(
                                null,
                                List.of("guard"),
                                null,
                                10);

                List<String> names = recommendations.stream().map(TagRecommendation::name).toList();

                assertTrue(names.contains("fundamentals"));
                assertTrue(names.contains("armbar"));
                assertTrue(names.contains("triangle"));
                // Nunca se recomienda un tag ya seleccionado.
                assertFalse(names.contains("guard"));
        }

        @Test
        public void testRecommendedTagsWithEmbeddingIncludesSemanticScore() {

                User user = createAndPersistUser("user_reco_semantic");

                createPublication(user,
                                "Guard to armbar",
                                "Classic armbar from closed guard.",
                                "url1",
                                "guard", "armbar");

                createPublication(user,
                                "Guard to triangle",
                                "Classic triangle from closed guard.",
                                "url2",
                                "guard", "triangle");

                float[] queryEmbedding = new float[384];
                queryEmbedding[0] = 1.0f;

                List<TagRecommendation> recommendations = publicationDao.findRecommendedTags(
                                null,
                                List.of("guard"),
                                queryEmbedding,
                                10);

                assertFalse(recommendations.isEmpty());

                // Todas las recomendaciones devuelven un semanticScore válido en el rango [0,
                // 1] aprox.
                for (TagRecommendation recommendation : recommendations) {
                        assertTrue(recommendation.semanticScore() >= 0.0);
                }
        }
}
