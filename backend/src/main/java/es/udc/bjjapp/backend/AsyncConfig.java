package es.udc.bjjapp.backend;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.aop.interceptor.AsyncUncaughtExceptionHandler;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.annotation.AsyncConfigurer;
import org.springframework.scheduling.annotation.EnableAsync;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;
import org.springframework.web.client.RestClient;
import java.util.concurrent.Executor;
import java.util.concurrent.ThreadPoolExecutor;

@Configuration
@EnableAsync
public class AsyncConfig implements AsyncConfigurer {

    private static final Logger logger = LoggerFactory.getLogger(AsyncConfig.class);

    @Value("${project.ai-service.url}")
    private String aiServiceUrl;

    /**
     * Pre-configured RestClient for the Python AI microservice.
     * Base URL is injected from application.yml: project.ai-service.url
     * Docker: overridden via AI_SERVICE_URL=http://ai-service:8082
     * Local dev: defaults to http://localhost:8082
     *
     * No defaultHeaders — contentType is set per-request in AiServiceDispatcher.
     */
    @Bean
    public RestClient aiServiceRestClient() {
        return RestClient.builder()
                .baseUrl(aiServiceUrl)
                .build();
    }

    /**
     * Dedicated thread pool for AI analysis tasks.
     * Isolated from the servlet thread pool so long-running Python calls
     * never starve normal HTTP request handling.
     */
    @Bean(name = "aiTaskExecutor")
    public Executor aiTaskExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(2);
        executor.setMaxPoolSize(5);
        executor.setQueueCapacity(10);
        executor.setThreadNamePrefix("ai-analysis-");
        // AbortPolicy: when queue is full, throw TaskRejectedException to the calling thread.
        // The caller (AnalysisOrchestratorServiceImpl) catches it and marks the publication ERROR.
        // CallerRunsPolicy is forbidden — it would block the servlet thread.
        executor.setRejectedExecutionHandler(new ThreadPoolExecutor.AbortPolicy());
        executor.initialize();
        return executor;
    }

    /**
     * Log unhandled exceptions from @Async void methods instead of silently swallowing them.
     */
    @Override
    public AsyncUncaughtExceptionHandler getAsyncUncaughtExceptionHandler() {
        return (ex, method, params) ->
                logger.error("[AsyncConfig] Unhandled exception in @Async method '{}': {}",
                        method.getName(), ex.getMessage(), ex);
    }
}
