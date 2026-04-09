package es.udc.bjjapp.backend.rest.controllers;

import com.fasterxml.jackson.annotation.JsonInclude;
import com.fasterxml.jackson.annotation.JsonProperty;
import com.fasterxml.jackson.databind.ObjectMapper;
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;

import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.util.List;

@RestController
@RequestMapping("/api/v1/rag")
public class RagController {

    private final HttpClient httpClient = HttpClient.newBuilder()
            .version(HttpClient.Version.HTTP_1_1)
            .build();

    @Autowired
    private ObjectMapper objectMapper;

    @Value("${project.ai-service.url}")
    private String aiServiceBaseUrl;

    @Value("${project.ai-service.internal-secret}")
    private String internalSecret;

    @PostMapping(path = "/query", consumes = MediaType.APPLICATION_JSON_VALUE, produces = MediaType.APPLICATION_JSON_VALUE)
    public ResponseEntity<RagQueryResponseDto> query(@RequestBody @Valid RagQueryRequestDto body) {
        try {
            String reqBody = objectMapper.writeValueAsString(body);
            HttpRequest request = HttpRequest.newBuilder()
                    .uri(URI.create(aiServiceBaseUrl.strip() + "/internal/rag/query"))
                    .header("Content-Type", "application/json")
                    .header("Accept", "application/json")
                    .header("X-Internal-Secret", internalSecret)
                    .POST(HttpRequest.BodyPublishers.ofString(reqBody))
                    .build();

            HttpResponse<String> response = httpClient.send(request, HttpResponse.BodyHandlers.ofString());
            if (response.statusCode() >= 200 && response.statusCode() < 300) {
                RagQueryResponseDto parsed = objectMapper.readValue(response.body(), RagQueryResponseDto.class);
                return ResponseEntity.ok(parsed);
            }

            throw new ResponseStatusException(
                    HttpStatus.SERVICE_UNAVAILABLE,
                    "ai-service returned HTTP " + response.statusCode()
            );
        } catch (IOException | InterruptedException e) {
            if (e instanceof InterruptedException) {
                Thread.currentThread().interrupt();
            }
            throw new ResponseStatusException(
                    HttpStatus.SERVICE_UNAVAILABLE,
                    "Failed to query ai-service",
                    e
            );
        }
    }

    @JsonInclude(JsonInclude.Include.NON_NULL)
    public static class RagQueryFiltersDto {
        private String category;
        private String technique;

        public String getCategory() {
            return category;
        }

        public void setCategory(String category) {
            this.category = category;
        }

        public String getTechnique() {
            return technique;
        }

        public void setTechnique(String technique) {
            this.technique = technique;
        }
    }

    public static class RagQueryRequestDto {
        @NotBlank
        private String query;
        private RagQueryFiltersDto filters;

        public String getQuery() {
            return query;
        }

        public void setQuery(String query) {
            this.query = query;
        }

        public RagQueryFiltersDto getFilters() {
            return filters;
        }

        public void setFilters(RagQueryFiltersDto filters) {
            this.filters = filters;
        }
    }

    @JsonInclude(JsonInclude.Include.NON_NULL)
    public static class RagSourceDto {
        @JsonProperty("publication_id")
        private String publicationId;
        private String title;

        @JsonProperty("block_index")
        private Integer blockIndex;

        public String getPublicationId() {
            return publicationId;
        }

        public void setPublicationId(String publicationId) {
            this.publicationId = publicationId;
        }

        public String getTitle() {
            return title;
        }

        public void setTitle(String title) {
            this.title = title;
        }

        public Integer getBlockIndex() {
            return blockIndex;
        }

        public void setBlockIndex(Integer blockIndex) {
            this.blockIndex = blockIndex;
        }
    }

    public static class RagQueryResponseDto {
        private String answer;
        private List<RagSourceDto> sources;

        public String getAnswer() {
            return answer;
        }

        public void setAnswer(String answer) {
            this.answer = answer;
        }

        public List<RagSourceDto> getSources() {
            return sources;
        }

        public void setSources(List<RagSourceDto> sources) {
            this.sources = sources;
        }
    }
}
