package es.udc.bjjapp.backend.model.services;

import es.udc.bjjapp.backend.model.exceptions.InstanceNotFoundException;
import es.udc.bjjapp.backend.rest.dtos.PythonCallbackDto;

public interface AnalysisOrchestratorService {

    /**
     * Initiates the Phase 3 pipeline for a given publication:
     * <ol>
     *   <li>Loads the Publication and validates it exists.</li>
     *   <li>Updates its status to PROCESSING.</li>
     *   <li>Dispatches an async HTTP request to the Python AI microservice.</li>
     * </ol>
     * Returns as soon as the dispatch is submitted — the controller can respond 202 immediately.
     *
     * @param publicationId the ID of the publication to analyse
     * @throws InstanceNotFoundException if no Publication with that ID exists
     */
    void startAnalysis(Long publicationId, boolean autoTag, boolean biometricTracking) throws InstanceNotFoundException;

    void startAnalysis(Long publicationId, boolean autoTag, boolean biometricTracking, boolean force) throws InstanceNotFoundException;

    /**
     * Processes the webhook callback from the Python AI microservice.
     * <p>
     * Phase 5A: Simplified to directly persist Annotation entities with feedback
     * provided by Python. No longer generates embeddings or calls LLM in Java.
     * For each detected frame:
     * <ol>
     *   <li>Extracts feedback from the frame (or uses "Analysis pending" fallback).</li>
     *   <li>Persists an Annotation entity with joint angles and feedback.</li>
     * </ol>
     * Updates the Publication status to COMPLETED or ERROR based on frame processing results.
     *
     * @param callbackDto the result payload sent by Python
     */
    void processWebhookResult(PythonCallbackDto callbackDto);
}
