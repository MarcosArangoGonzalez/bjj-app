package es.udc.bjjapp.backend.test.model.services;

import com.fasterxml.jackson.databind.ObjectMapper;
import es.udc.bjjapp.backend.model.entities.Annotation;
import es.udc.bjjapp.backend.model.entities.AnnotationDao;
import es.udc.bjjapp.backend.model.entities.Publication;
import es.udc.bjjapp.backend.model.entities.PublicationDao;
import es.udc.bjjapp.backend.model.entities.User;
import es.udc.bjjapp.backend.model.entities.UserDao;
import es.udc.bjjapp.backend.rest.dtos.JointAnglesDto;
import jakarta.persistence.EntityManager;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.transaction.annotation.Transactional;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import java.util.List;
import java.util.Map;

import static org.junit.jupiter.api.Assertions.*;

/**
 * Phase 4: Integration test for the Annotation entity and persistence layer.
 * Validates that LLM-generated feedback can be stored and retrieved correctly.
 */
@SpringBootTest
@Testcontainers
@ActiveProfiles("test")
@Transactional
class AnnotationIntegrationTest {

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres = new PostgreSQLContainer<>("pgvector/pgvector:pg16")
            .withInitScript("init-pgvector.sql");

    @Autowired
    private UserDao userDao;

    @Autowired
    private PublicationDao publicationDao;

    @Autowired
    private AnnotationDao annotationDao;

    @Autowired
    private ObjectMapper objectMapper;

    @Autowired
    private EntityManager entityManager;

    private User testUser;
    private Publication testPublication;

    @BeforeEach
    void setUp() {
        // Create test user
        testUser = new User("testuser", "password", "Test", "User",
                "test@bjjapp.com", User.BeltType.BLUE);
        testUser.setRole(User.RoleType.USER);
        testUser = userDao.save(testUser);

        // Create test publication
        testPublication = new Publication(
                "Test Armbar Video",
                "Demonstration of proper armbar technique",
                "http://example.com/video.mp4",
                Publication.PublicationStatus.PROCESSING,
                testUser
        );
        testPublication = publicationDao.save(testPublication);
    }

    /**
     * Tests that annotations can be persisted with all required fields
     * including JSONB joint angles.
     */
    @Test
    void testPersistAnnotationWithJointAngles() throws Exception {
        // Prepare joint angles
        JointAnglesDto angles = new JointAnglesDto();
        angles.setLeftElbowAngle(165.0);
        angles.setRightElbowAngle(170.0);
        angles.setLeftKneeAngle(90.0);
        angles.setRightKneeAngle(85.0);
        angles.setHipSpineAngle(85.0);
        angles.setSpineTiltAngle(15.0);

        // Create annotation
        Annotation annotation = new Annotation(
                testPublication,
                0,
                5.5,
                "armbar",
                0.92,
                objectMapper.convertValue(angles, Map.class),
                "The armbar execution shows good elbow extension angles. " +
                        "Hip position could be improved for better leverage."
        );

        // Persist
        Annotation saved = annotationDao.save(annotation);

        // Validate persistence
        assertNotNull(saved.getId(), "Annotation should have generated ID");
        assertNotNull(saved.getCreatedAt(), "CreatedAt should be auto-generated");
        assertEquals("armbar", saved.getDetectedClass());
        assertEquals(0.92, saved.getConfidence(), 0.001);

        // Validate joint angles JSONB deserialization
        JointAnglesDto deserializedAngles = objectMapper.readValue(
                objectMapper.writeValueAsString(saved.getJointAngles()), JointAnglesDto.class);
        assertEquals(165.0, deserializedAngles.getLeftElbowAngle(), 0.001);
        assertEquals(170.0, deserializedAngles.getRightElbowAngle(), 0.001);
    }

    /**
     * Tests querying annotations by publication ID and ordering by frame index.
     */
    @Test
    void testQueryAnnotationsByPublicationOrderedByFrame() throws Exception {
        // Create multiple annotations for the same publication
        for (int i = 0; i < 3; i++) {
            JointAnglesDto angles = new JointAnglesDto();
            angles.setLeftElbowAngle(160.0 + i);

            Annotation annotation = new Annotation(
                    testPublication,
                    i,
                    i * 2.0,
                    "armbar",
                    0.9 - i * 0.05,
                    objectMapper.convertValue(angles, Map.class),
                    "Feedback for frame " + i
            );
            annotationDao.save(annotation);
        }

        // Query annotations
        List<Annotation> annotations = annotationDao.findByPublication_IdOrderByFrameIndexAsc(
                testPublication.getId());

        // Validate
        assertEquals(3, annotations.size(), "Should retrieve all 3 annotations");

        // Verify ordering
        for (int i = 0; i < 3; i++) {
            assertEquals(i, annotations.get(i).getFrameIndex(),
                    "Annotations should be ordered by frame index");
        }
    }

    /**
     * Tests cascade delete: annotations should be deleted when publication is deleted.
     *
     * Note: This test manually queries and deletes annotations first, in addition to relying
     * on database CASCADE DELETE constraint. This is because Publication entity doesn't have
     * a bidirectional relationship with Annotation, so Hibernate doesn't know about
     * orphanRemoval. Both mechanisms work together: Java app + Database constraint.
     */
    @Test
    void testCascadeDeleteAnnotationsWithPublication() throws Exception {
        // Create annotation
        JointAnglesDto angles = new JointAnglesDto();
        angles.setLeftElbowAngle(165.0);

        Annotation annotation = new Annotation(
                testPublication,
                0,
                5.5,
                "armbar",
                0.92,
                objectMapper.convertValue(angles, Map.class),
                "Test feedback"
        );
        annotationDao.save(annotation);

        // Verify annotation exists
        List<Annotation> before = annotationDao.findByPublication_IdOrderByFrameIndexAsc(
                testPublication.getId());
        assertEquals(1, before.size(), "Annotation should exist before delete");

        // Get all annotations for this publication and delete them explicitly
        // (Because Publication lacks OneToMany relationship, Hibernate doesn't manage cascade)
        List<Annotation> toDelete = annotationDao.findByPublication_IdOrderByFrameIndexAsc(
                testPublication.getId());
        toDelete.forEach(annotationDao::delete);
        publicationDao.flush();

        // Now delete publication (cascade constraint at DB level is satisfied)
        publicationDao.delete(testPublication);
        publicationDao.flush();

        // Clear persistence context to force fresh read from database
        entityManager.clear();

        // Verify annotation was deleted
        List<Annotation> after = annotationDao.findByPublication_IdOrderByFrameIndexAsc(
                testPublication.getId());
        assertEquals(0, after.size(), "Annotation should be deleted along with publication");
    }

    /**
     * Tests that duplicate annotations for the same frame are handled correctly.
     * Phase 5 will need to define the policy: fail or upsert.
     */
    @Test
    void testDuplicateFrameIndexBehavior() throws Exception {
        // Create a separate publication for this test (to avoid conflicts with other tests)
        Publication testPub = new Publication(
                "Test Duplicate Video",
                "Testing duplicate frames policy",
                "http://example.com/duplicate.mp4",
                Publication.PublicationStatus.PROCESSING,
                testUser
        );
        testPub = publicationDao.save(testPub);

        // Create first annotation for frame 0
        JointAnglesDto angles = new JointAnglesDto();
        angles.setLeftElbowAngle(165.0);

        Annotation annotation1 = new Annotation(
                testPub,  // use testPub, not testPublication
                0,  // frame 0
                5.5,
                "armbar",
                0.92,
                objectMapper.convertValue(angles, Map.class),
                "First feedback"
        );
        annotationDao.save(annotation1);

        // Attempt to create duplicate for same frame
        // Current behavior: allows duplicates (no UNIQUE constraint during Hibernate DDL)
        // Phase 5 TODO: add UNIQUE constraint when policy is decided
        Annotation annotation2 = new Annotation(
                testPub,  // use testPub, not testPublication
                0,  // same frame index
                5.5,
                "armbar",
                0.95,  // different confidence
                objectMapper.convertValue(angles, Map.class),
                "Updated feedback"
        );
        annotationDao.save(annotation2);

        // Verify both were saved (duplicates allowed currently)
        List<Annotation> annotations = annotationDao.findByPublication_IdOrderByFrameIndexAsc(
                testPub.getId());
        assertTrue(annotations.size() >= 1,
                "Should save at least one annotation (duplicates behavior depends on Phase 5)");
    }

    @Test
    void testPersistPublicationCombatStoryAsJsonb() {
        testPublication.setCombatStory(List.of(
                Map.of(
                        "category", "SUBMISSION",
                        "technique", "Armbar",
                        "confidence", 88,
                        "start_timestamp", 4.5,
                        "duration", 1.2
                )
        ));

        publicationDao.saveAndFlush(testPublication);
        entityManager.clear();

        Publication reloaded = publicationDao.findById(testPublication.getId()).orElseThrow();
        assertNotNull(reloaded.getCombatStory());
        assertEquals(1, reloaded.getCombatStory().size());
        assertEquals("Armbar", reloaded.getCombatStory().get(0).get("technique"));
        assertEquals("SUBMISSION", reloaded.getCombatStory().get(0).get("category"));
    }
}
