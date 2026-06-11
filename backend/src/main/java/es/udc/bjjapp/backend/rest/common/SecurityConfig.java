package es.udc.bjjapp.backend.rest.common;

import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.authentication.UsernamePasswordAuthenticationFilter;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.CorsConfigurationSource;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

import java.util.Arrays;

@Configuration
@EnableWebSecurity
public class SecurityConfig {

	@Autowired
	private JwtGenerator jwtGenerator;

	@Bean
	public SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {

		http.cors(Customizer.withDefaults())
				.csrf((csrf) -> csrf.disable())
				.sessionManagement(
						(sessionManagement) -> sessionManagement.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
				.addFilterBefore(new JwtFilter(jwtGenerator), UsernamePasswordAuthenticationFilter.class)
				.authorizeHttpRequests((authorize) -> authorize
						// Webhook has no JWT — called by internal Python microservice (FIRST rule)
						.requestMatchers(HttpMethod.POST, "/api/v1/analysis/webhook").permitAll()
						.requestMatchers(HttpMethod.POST, "/users/signUp").permitAll()
						.requestMatchers(HttpMethod.POST, "/users/login").permitAll()
						.requestMatchers(HttpMethod.POST, "/users/loginFromServiceToken").permitAll()
						.requestMatchers(HttpMethod.PUT, "/users/*").hasAuthority("USER")
						.requestMatchers(HttpMethod.POST, "/users/*/changePassword").hasAuthority("USER")
						// Publications API — public read, authenticated write
						.requestMatchers(HttpMethod.GET, "/api/v1/publications/mine").hasAnyAuthority("USER", "PROFESSOR", "ADMIN")
						.requestMatchers(HttpMethod.GET, "/api/v1/publications").permitAll()
						.requestMatchers(HttpMethod.GET, "/api/v1/publications/*").permitAll()
						.requestMatchers(HttpMethod.GET, "/api/v1/publications/*/video").permitAll()
						.requestMatchers(HttpMethod.GET, "/api/v1/publications/*/story").permitAll()
						.requestMatchers(HttpMethod.GET, "/api/v1/publications/*/annotations").permitAll()
						.requestMatchers(HttpMethod.POST, "/api/v1/publications").hasAnyAuthority("USER", "PROFESSOR", "ADMIN")
						.requestMatchers("/api/v1/publications/upload").authenticated()
						.requestMatchers(HttpMethod.PATCH, "/api/v1/publications/*").hasAnyAuthority("USER", "PROFESSOR", "ADMIN")
						.requestMatchers(HttpMethod.POST, "/api/v1/publications/*/publish").hasAnyAuthority("USER", "PROFESSOR", "ADMIN")
						.requestMatchers(HttpMethod.POST, "/api/v1/publications/*/rag-review").hasAnyAuthority("PROFESSOR", "ADMIN")
						.requestMatchers(HttpMethod.DELETE, "/api/v1/publications/*").hasAnyAuthority("USER", "PROFESSOR", "ADMIN")
						.requestMatchers(HttpMethod.POST, "/api/v1/rag/query").authenticated()
						// Tag vocabulary and recommendations — public read
						.requestMatchers(HttpMethod.GET, "/api/v1/tags").permitAll()
						.requestMatchers(HttpMethod.GET, "/api/v1/publications/recommended-tags").permitAll()
						// Phase 5C: Internal API for Data Flywheel
						// No JWT required — Python validates X-Internal-Secret header
						.requestMatchers(HttpMethod.GET, "/api/v1/publications/vectorization-pending").permitAll()
						.requestMatchers(HttpMethod.GET, "/api/v1/publications/completed-for-rag").permitAll()
						.requestMatchers(HttpMethod.PATCH, "/api/v1/publications/*/vectorized").permitAll()
						.requestMatchers("/api/v1/internal/**").permitAll()
						// Triggering an analysis requires an authenticated user
						.requestMatchers(HttpMethod.POST, "/api/v1/analysis/*/start").hasAnyAuthority("USER", "PROFESSOR", "ADMIN")
						// Health check endpoint (used by test-e2e.sh)
						.requestMatchers(HttpMethod.GET, "/api/v1/health").permitAll()
						// Swagger / OpenAPI — acceso público
						.requestMatchers("/swagger-ui/**", "/swagger-ui.html",
								"/v3/api-docs/**", "/v3/api-docs")
						.permitAll()
						.requestMatchers("/error").permitAll()
						.anyRequest().denyAll());

		return http.build();

	}

	@Bean
	public CorsConfigurationSource corsConfigurationSource() {

		CorsConfiguration config = new CorsConfiguration();
		UrlBasedCorsConfigurationSource source = new UrlBasedCorsConfigurationSource();

		config.setAllowCredentials(true);
		config.setAllowedOriginPatterns(Arrays.asList("*"));
		config.addAllowedHeader("*");
		config.setAllowedMethods(Arrays.asList("GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"));

		source.registerCorsConfiguration("/**", config);

		return source;

	}

}
