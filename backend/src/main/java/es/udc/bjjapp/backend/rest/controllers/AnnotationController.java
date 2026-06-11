package es.udc.bjjapp.backend.rest.controllers;

import es.udc.bjjapp.backend.model.exceptions.InstanceNotFoundException;
import es.udc.bjjapp.backend.model.services.AnalysisOrchestratorService;
import es.udc.bjjapp.backend.rest.dtos.PythonCallbackDto;
import jakarta.validation.Valid;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpStatus;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;

/**
 * REST controller for the Phase 3 automated annotation pipeline.
 *
 * <p>Exposes two endpoints:
 * <ul>
 *   <li>{@code POST /api/v1/analysis/{publicationId}/start}
 *       — authenticated; triggers async video analysis.</li>
 *   <li>{@code POST /api/v1/analysis/webhook}
 *       — unauthenticated internal callback; receives results from the Python microservice.</li>
 * </ul>
 *
 * <p>{@link es.udc.bjjapp.backend.rest.common.CommonControllerAdvice} handles
 * {@link InstanceNotFoundException} (→ 404) and {@link es.udc.bjjapp.backend.model.exceptions.PermissionException}
 * (→ 403) globally, so no local {@code @ExceptionHandler} is needed here.
 */
@RestController
@RequestMapping("/api/v1/analysis")
public class AnnotationController {

    @Autowired
    private AnalysisOrchestratorService analysisOrchestratorService;

    @Value("${project.ai-service.webhook-secret}")
    private String webhookSecret;

    /**
     * Starts the AI annotation pipeline for a publication.
     * Returns 202 Accepted immediately; processing continues asynchronously.
     *
     * <p>Requires a valid JWT bearer token (USER role).
     *
     * @param authentication Spring Security principal — principal is the userId (Long) set by JwtFilter
     * @param publicationId  the ID of the publication to analyse
     * @throws InstanceNotFoundException if no Publication with that ID exists (→ 404 via CommonControllerAdvice)
     */
    @PostMapping("/{publicationId}/start")
    @ResponseStatus(HttpStatus.ACCEPTED)
    public void startAnalysis(
            Authentication authentication,
            @PathVariable Long publicationId,
            @RequestParam(defaultValue = "true") boolean autoTag,
            @RequestParam(defaultValue = "false") boolean biometricTracking,
            @RequestParam(defaultValue = "false") boolean force) throws InstanceNotFoundException {

        Long userId = (Long) authentication.getPrincipal();
        analysisOrchestratorService.startAnalysis(publicationId, autoTag, biometricTracking, force);
    }

    /**
     * Webhook endpoint called by the Python AI microservice upon completion of video processing.
     * Validates the shared secret in {@code X-Webhook-Secret} before processing.
     *
     * <p>Returns 204 on success, 401 if the secret is missing or wrong.
     *
     * @param secret      shared secret sent by Python in the {@code X-Webhook-Secret} header
     * @param callbackDto the analysis result payload posted by Python
     */
    @PostMapping("/webhook")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    public void handleWebhook(
            @RequestHeader("X-Webhook-Secret") String secret,
            @RequestBody @Valid PythonCallbackDto callbackDto) {

        if (!webhookSecret.equals(secret)) {
            throw new ResponseStatusException(HttpStatus.UNAUTHORIZED, "Invalid webhook secret");
        }
        analysisOrchestratorService.processWebhookResult(callbackDto);
    }
}
