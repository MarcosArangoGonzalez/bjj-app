package es.udc.bjjapp.backend.rest.common;

import java.io.IOException;
import java.util.HashSet;
import java.util.Set;

import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import jakarta.servlet.http.HttpFilter;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.http.HttpHeaders;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.core.context.SecurityContextHolder;

public class JwtFilter extends HttpFilter {

	private static final Logger logger = LoggerFactory.getLogger(JwtFilter.class);

	private JwtGenerator jwtGenerator;

	public JwtFilter(JwtGenerator jwtGenerator) {

		this.jwtGenerator = jwtGenerator;

	}

	@Override
	protected void doFilter(HttpServletRequest request, HttpServletResponse response, FilterChain filterChain)
			throws ServletException, IOException {

		// Webhook endpoint uses its own X-Webhook-Secret authentication — skip JWT entirely
		if ("/api/v1/analysis/webhook".equals(request.getRequestURI())) {
			filterChain.doFilter(request, response);
			return;
		}

		String authHeaderValue = request.getHeader(HttpHeaders.AUTHORIZATION);

		logger.info("[JwtFilter] {} {} — Authorization: {}",
				request.getMethod(), request.getRequestURI(),
				authHeaderValue != null ? authHeaderValue.substring(0, Math.min(30, authHeaderValue.length())) + "..." : "MISSING");

		if (authHeaderValue == null || !authHeaderValue.startsWith("Bearer ")) {
			filterChain.doFilter(request, response);
			return;
		}

		try {

			String serviceToken = authHeaderValue.replace("Bearer ", "");
			JwtInfo jwtInfo = jwtGenerator.getInfo(serviceToken);

			request.setAttribute("serviceToken", serviceToken);
			request.setAttribute("userId", jwtInfo.getUserId());

			configureSecurityContext(jwtInfo.getUserId(), jwtInfo.getRole());

		} catch (Exception e) {
			logger.warn("[JwtFilter] Token validation failed: {}", e.getMessage());
		}

		filterChain.doFilter(request, response);

	}

	private void configureSecurityContext(Long userId, String role) {

		Set<GrantedAuthority> authorities = new HashSet<>();
		// Store the role as-is (e.g. "USER") — SecurityConfig uses hasAuthority("USER")
		authorities.add(new SimpleGrantedAuthority(role));

		logger.info("[JwtFilter] userId={} authorities={}", userId, authorities);

		SecurityContextHolder.getContext().setAuthentication(
				new UsernamePasswordAuthenticationToken(userId, null, authorities));

	}

}
