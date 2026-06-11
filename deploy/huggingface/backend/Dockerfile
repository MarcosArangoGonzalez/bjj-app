FROM maven:3.9-eclipse-temurin-25 AS build
WORKDIR /app
COPY backend/pom.xml .
RUN mvn dependency:go-offline -q
COPY backend/src ./src
RUN mvn package -DskipTests -q

FROM eclipse-temurin:25-jre AS jre

FROM pgvector/pgvector:pg16

ENV JAVA_HOME=/opt/java/openjdk \
    PATH=/opt/java/openjdk/bin:$PATH \
    POSTGRES_DB=bjjapp \
    POSTGRES_USER=bjj \
    POSTGRES_PASSWORD=bjj \
    DATASOURCE_URL=jdbc:postgresql://127.0.0.1:5432/bjjapp \
    DATASOURCE_USERNAME=bjj \
    DATASOURCE_PASSWORD=bjj \
    SPRING_JPA_HIBERNATE_DDL_AUTO=none \
    AI_SERVICE_URL=https://blueblet-bjj-ai-service.hf.space \
    AI_CALLBACK_URL=https://blueblet-bjj-backend.hf.space/api/v1/analysis/webhook \
    AI_WEBHOOK_SECRET=dev-secret-change-in-prod \
    AI_INTERNAL_SECRET=dev-internal-secret-change-in-prod \
    JWT_SIGN_KEY=change-me-in-production-min-32-chars \
    VIDEOS_STORAGE_DIR=/tmp/bjj-videos \
    STORAGE_PROVIDER=local

COPY --from=jre /opt/java/openjdk /opt/java/openjdk

WORKDIR /app
COPY --from=build /app/target/*.jar /app/app.jar
COPY backend/src/sql/1-PostgresCreateTables.sql /docker-entrypoint-initdb.d/1-schema.sql
COPY backend/src/sql/2-PostgresCreateData.sql /docker-entrypoint-initdb.d/2-seed.sql
COPY deploy/huggingface/backend/start.sh /app/start.sh

RUN chmod +x /app/start.sh && mkdir -p /tmp/bjj-videos

EXPOSE 8080
CMD ["/app/start.sh"]
