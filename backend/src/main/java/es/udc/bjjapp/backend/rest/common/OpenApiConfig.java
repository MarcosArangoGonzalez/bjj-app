package es.udc.bjjapp.backend.rest.common;

import io.swagger.v3.oas.models.Components;
import io.swagger.v3.oas.models.OpenAPI;
import io.swagger.v3.oas.models.info.Info;
import io.swagger.v3.oas.models.security.SecurityRequirement;
import io.swagger.v3.oas.models.security.SecurityScheme;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OpenApiConfig {

    private static final String SCHEME_NAME = "bearerAuth";

    @Bean
    public OpenAPI bjjAppOpenAPI() {
        return new OpenAPI()
                .info(new Info()
                        .title("BJJ App API")
                        .description("API REST para la aplicación BJJ. " +
                                "Los endpoints protegidos requieren un JWT en la cabecera " +
                                "Authorization: Bearer <token>.")
                        .version("1.0.0"))
                // Registramos el esquema de seguridad Bearer JWT
                .components(new Components()
                        .addSecuritySchemes(SCHEME_NAME, new SecurityScheme()
                                .name(SCHEME_NAME)
                                .type(SecurityScheme.Type.HTTP)
                                .scheme("bearer")
                                .bearerFormat("JWT")))
                // Lo aplicamos globalmente a todos los endpoints
                .addSecurityItem(new SecurityRequirement().addList(SCHEME_NAME));
    }
}
