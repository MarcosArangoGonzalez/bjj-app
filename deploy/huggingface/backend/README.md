---
title: BJJ Backend
emoji: 🥋
colorFrom: green
colorTo: blue
sdk: docker
app_port: 8080
pinned: false
---

# BJJ Backend

Demo Docker Space for the `bjj-app` Spring Boot backend.

This Space runs Spring Boot and an embedded PostgreSQL + pgvector instance in the same container. It is intended for demos only: database contents are not durable unless Hugging Face persistent storage is attached.

## Endpoints

- `GET /api/v1/health`
- `POST /users/signUp`
- `POST /users/login`
- `GET /api/v1/publications`
- `POST /api/v1/rag/query`

## Connected Services

- AI service: `https://blueblet-bjj-ai-service.hf.space`
- Frontend: `https://blueblet-bjj-frontend.hf.space`

## Demo Caveat

The database is initialized from `backend/src/sql/1-PostgresCreateTables.sql` and `backend/src/sql/2-PostgresCreateData.sql` on first boot. Free Spaces can restart or sleep, so this is not production persistence.
