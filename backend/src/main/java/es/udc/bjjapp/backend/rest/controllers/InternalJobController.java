package es.udc.bjjapp.backend.rest.controllers;

import es.udc.bjjapp.backend.model.entities.ProcessingJob;
import es.udc.bjjapp.backend.model.entities.ProcessingJobDao;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.data.domain.PageRequest;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;

import java.time.Instant;
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

/**
 * Internal endpoints polled by the local Python worker.
 * All routes validate X-Internal-Secret — never exposed publicly.
 */
@RestController
@RequestMapping("/api/v1/internal/jobs")
public class InternalJobController {

    @Value("${project.ai-service.internal-secret}")
    private String internalSecret;

    @Autowired
    private ProcessingJobDao processingJobDao;

    private void checkSecret(String secret) {
        if (!internalSecret.equals(secret)) {
            throw new ResponseStatusException(HttpStatus.UNAUTHORIZED, "Invalid X-Internal-Secret");
        }
    }

    /** Returns up to `limit` pending jobs for the worker to pick up. */
    @GetMapping("/pending")
    public List<Map<String, Object>> getPending(
            @RequestHeader("X-Internal-Secret") String secret,
            @RequestParam(defaultValue = "5") int limit) {
        checkSecret(secret);
        return processingJobDao
                .findByStatusOrderByCreatedAtAsc(ProcessingJob.Status.pending, PageRequest.of(0, limit))
                .stream()
                .map(job -> Map.<String, Object>of(
                        "id", job.getId(),
                        "type", job.getType().name(),
                        "publication_id", job.getPublication().getId(),
                        "attempts", job.getAttempts(),
                        "created_at", job.getCreatedAt().toString()
                ))
                .collect(Collectors.toList());
    }

    /** Worker calls this to update job status (running → done | failed). */
    @PatchMapping("/{id}")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    public void updateJob(
            @RequestHeader("X-Internal-Secret") String secret,
            @PathVariable Long id,
            @RequestBody Map<String, String> body) {
        checkSecret(secret);

        ProcessingJob job = processingJobDao.findById(id)
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "Job not found"));

        String status = body.get("status");
        if (status != null) {
            job.setStatus(ProcessingJob.Status.valueOf(status));
        }
        if ("running".equals(status)) {
            job.setStartedAt(Instant.now());
            job.setAttempts(job.getAttempts() + 1);
        }
        if ("done".equals(status) || "failed".equals(status)) {
            job.setFinishedAt(Instant.now());
        }
        if (body.containsKey("error_message")) {
            job.setErrorMessage(body.get("error_message"));
        }
        processingJobDao.save(job);
    }
}
