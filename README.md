# BJJ App

Aplicación web para analizar vídeos de Brazilian Jiu-Jitsu, extraer información técnica del combate y convertir las sesiones en una biblioteca consultable mediante búsqueda, etiquetas y un asistente RAG.

El sistema combina una interfaz web, un backend transaccional y un servicio de IA especializado en visión por computador, clasificación de posiciones, generación de anotaciones y recuperación de conocimiento.

## Por qué existe

El aprendizaje de BJJ depende mucho del vídeo: clases, sparring, competiciones y revisiones técnicas. El problema es que estos vídeos suelen quedar como material poco estructurado. Para encontrar una transición, una posición o un error técnico hay que ver el vídeo manualmente, recordar dónde aparece y tomar notas fuera del sistema.

BJJ App nace para reducir esa fricción:

- Organiza vídeos propios o públicos en una biblioteca.
- Analiza sesiones de entrenamiento de forma automática.
- Genera una línea temporal técnica del combate.
- Permite buscar contenido por texto, etiquetas y técnicas detectadas.
- Ofrece un tutor RAG que responde usando el conocimiento extraído de las publicaciones.

## Problemas encontrados

Durante el desarrollo aparecieron varios retos técnicos:

- **El vídeo no es una fuente uniforme**: la aplicación debía aceptar ficheros locales, enlaces directos y vídeos de plataformas como YouTube.
- **El análisis tarda más que una petición HTTP normal**: procesar frames, modelos de visión y llamadas a LLM exige ejecución asíncrona y callbacks.
- **Las detecciones frame a frame son ruidosas**: una predicción aislada no siempre representa una técnica real; hacía falta agrupar ventanas temporales y priorizar posiciones, transiciones y sumisiones.
- **Los modelos no siempre coinciden**: YOLO, clasificadores RF, Roboflow y visión con Gemini pueden producir resultados distintos, por lo que se aplican reglas de fusión y fallback.
- **El conocimiento generado debía ser reutilizable**: no bastaba con guardar anotaciones; había que vectorizar contenido para responder preguntas con fuentes.
- **La arquitectura creció en varias capas**: separar Spring Boot, FastAPI, PostgreSQL, ChromaDB y Next.js obligó a definir secretos internos, health checks, volúmenes y scripts de desarrollo.
- **Mantener paridad con un PoC previo**: se incorporó un modo de compatibilidad para reutilizar la tubería Python que ya funcionaba mientras se consolidaba la arquitectura final.

## Solución

La aplicación se divide en tres piezas principales:

- **Frontend Next.js**: interfaz para autenticación, carga de vídeos, feed, análisis individual, perfil y tutor RAG.
- **Backend Spring Boot**: API principal, seguridad JWT, persistencia, gestión de publicaciones, usuarios, etiquetas, anotaciones y orquestación del análisis.
- **AI Service FastAPI**: microservicio Python encargado de analizar vídeos, extraer detecciones, generar combat stories, alimentar el sistema RAG y devolver resultados al backend mediante webhook.

Flujo simplificado:

1. El usuario sube un vídeo o registra una URL.
2. El backend crea una publicación en estado `UPLOADED`.
3. El usuario inicia el análisis desde el Studio.
4. Spring Boot llama al servicio Python y marca la publicación como `PROCESSING`.
5. FastAPI analiza el vídeo en segundo plano.
6. El servicio Python envía el resultado al webhook del backend.
7. El backend guarda anotaciones, etiquetas, técnica principal y línea temporal.
8. La publicación puede publicarse en el feed y usarse como fuente para el RAG.

## Funcionalidades

### Usuarios

- Registro e inicio de sesión.
- Autenticación mediante JWT.
- Perfil de usuario con cinturón de BJJ.
- Cambio de contraseña.

### Publicaciones

- Creación de publicaciones de vídeo.
- Subida de ficheros locales.
- Soporte para YouTube y URLs directas.
- Feed público con búsqueda, filtros y paginación.
- Gestión de publicaciones propias.
- Publicación u ocultación de sesiones analizadas.
- Reproducción de vídeo local desde el backend.

### Análisis de vídeo

- Procesamiento asíncrono.
- Estados de publicación: `UPLOADED`, `PROCESSING`, `COMPLETED`, `ERROR`.
- Detección de frames relevantes.
- Clasificación de posiciones, transiciones y sumisiones.
- Cálculo de información biomecánica y ángulos articulares.
- Feedback técnico por frame cuando está disponible.
- Generación de una línea temporal o `combat_story` con bloques técnicos.

### Etiquetado y búsqueda

- Etiquetas manuales y automáticas.
- Taxonomía técnica de BJJ.
- Recomendación de etiquetas relacionadas.
- Búsqueda por palabras clave.
- Filtros por etiquetas.
- Búsqueda semántica preparada desde backend y RAG.

### Tutor RAG

- Página de consulta conversacional.
- Filtros por categoría y técnica.
- Memoria de sesión mediante resumen conversacional.
- Respuestas con fuentes enlazadas a publicaciones.
- Confianza, advertencias y modo de respuesta cuando el agente las devuelve.
- Uso de ChromaDB y embeddings para recuperar conocimiento técnico.

### Data Flywheel

- Vectorización de publicaciones completadas.
- Persistencia de conocimiento en ChromaDB.
- Endpoint manual para lanzar el proceso de vectorización.
- Integración prevista con Roboflow para recopilar ejemplos difíciles.

## Stack detallado

El stack se mantiene en versiones recientes y estables. Se priorizan versiones con soporte claro frente a releases experimentales o fuera del rango soportado por el framework principal. Por eso el backend usa Java 25 con Spring Boot 4, el frontend usa Node 24 LTS y el servicio Python mantiene LangChain 0.3.x mientras el código siga usando sus APIs actuales.

### Frontend

- **Node.js 24 LTS** en Docker.
- **Next.js 16.2.4** con App Router.
- **React 19.2.5**.
- **TypeScript**.
- **Tailwind CSS 4.2.4**.
- **TanStack React Query 5.100.5** para datos remotos, caché y polling.
- **Zustand 5.0.12** para estado de autenticación.
- **Axios 1.15.2** para llamadas HTTP.
- **Lucide React 1.11.0** y Material Symbols para iconografía.

### Backend

- **Java 25**.
- **Spring Boot 4.0.5**.
- **Spring Web** para API REST.
- **Spring Security** con JWT.
- **Spring Data JPA** para persistencia.
- **Bean Validation** para validación de DTOs.
- **MapStruct 1.6.3** para mapeos.
- **JJWT 0.13.0** para tokens.
- **Springdoc OpenAPI 3.0.3** para documentación Swagger.
- **Maven** como gestor de build.
- **Testcontainers** para pruebas con PostgreSQL.

Java 26 existe, pero Spring Boot 4.0.x documenta soporte hasta Java 25. Por ese motivo Java 25 es la versión objetivo actual del proyecto.

### Servicio de IA

- **Python 3.12** en Docker.
- **FastAPI 0.136.1** y **Uvicorn 0.46.0**.
- **Pydantic 2.13.3** y **pydantic-settings 2.14.0**.
- **OpenCV** para lectura y procesamiento de vídeo.
- **Ultralytics YOLO 8.4+** para pose/detección.
- **Random Forest** entrenado para clasificación de posiciones.
- **Gemini Vision** como fallback visual.
- **Roboflow** para clasificación técnica y data flywheel.
- **LangChain 0.3.x** para agentes y RAG.
- **ChromaDB 1.5.8** como base vectorial.
- **sentence-transformers 5.4.1** con `all-MiniLM-L6-v2` para embeddings.
- **yt-dlp 2026.3.17** para resolver fuentes de vídeo online.
- **APScheduler 3.11.0** para tareas programadas.

LangChain 1.x no se usa todavía porque requiere migrar llamadas existentes a `langchain.agents`, `langchain.prompts`, `text_splitter` y componentes comunitarios. Esa migración queda separada de la actualización base de dependencias.

### Datos e infraestructura

- **PostgreSQL 16** con imagen `pgvector/pgvector`.
- **ChromaDB** persistente para conocimiento vectorial.
- **Docker Compose** para levantar servicios principales.
- Volumen compartido para vídeos locales.
- Secretos internos para comunicación backend ↔ servicio de IA.
- Health checks en backend y ai-service.

## Estructura del repositorio

```text
backend/       API Spring Boot, dominio, persistencia y seguridad
frontend/      Aplicación Next.js
ai-service/    Microservicio FastAPI de análisis, visión y RAG
scripts/       Scripts de desarrollo y stack de paridad
docker/        Recursos auxiliares de despliegue
```

## Puesta en marcha

Para compilar el backend fuera de Docker hace falta un JDK compatible con el `release` configurado en Maven. Actualmente el proyecto requiere **JDK 25**. Si el entorno local sigue en Java 21, la compilación limpia local fallará, aunque el Dockerfile del backend ya usa Temurin 25.

### Stack base

```bash
./scripts/dev.sh infra-up
./scripts/dev.sh frontend-up
```

Servicios principales:

- Frontend: `http://localhost:3000`
- Backend: `http://localhost:8080`
- PostgreSQL: `localhost:5432`

### Stack con análisis y RAG

```bash
./scripts/dev.sh parity-up
```

Este modo levanta:

- PostgreSQL.
- Backend Spring Boot.
- Frontend Next.js.
- `ai-service` en `http://localhost:8082`.
- Volumen compartido para vídeos.
- ChromaDB persistente.
- Montaje del PoC Python para modo de paridad.

Parar el stack:

```bash
./scripts/dev.sh parity-down
```

Comprobar estado:

```bash
./scripts/dev.sh status
./scripts/dev.sh health
```

## Variables relevantes

Las variables pueden definirse en `.env` o `ai-service/.env` según el servicio:

- `AI_WEBHOOK_SECRET`: secreto usado por el webhook de análisis.
- `AI_INTERNAL_SECRET`: secreto para llamadas internas al RAG.
- `AI_SERVICE_URL`: URL del servicio FastAPI desde el backend.
- `AI_CALLBACK_URL`: webhook del backend consumido por el servicio Python.
- `GEMINI_API_KEY`: clave para Gemini.
- `GROQ_API_KEY`: clave opcional para Groq.
- `ROBOFLOW_API_KEY`: clave opcional para Roboflow.
- `HOST_VIDEOS_DIR`: carpeta local compartida para vídeos.
- `CHROMA_DIR`: carpeta local para persistencia de ChromaDB.
- `POC_ROOT`: ruta del PoC Python usado en modo de paridad.

## Endpoints principales

### Backend

- `POST /users/signUp`
- `POST /users/login`
- `GET /api/v1/publications`
- `POST /api/v1/publications`
- `POST /api/v1/publications/upload`
- `GET /api/v1/publications/mine`
- `GET /api/v1/publications/{id}`
- `GET /api/v1/publications/{id}/annotations`
- `GET /api/v1/publications/{id}/story`
- `POST /api/v1/analysis/{publicationId}/start`
- `POST /api/v1/rag/query`
- `GET /api/v1/health`

### AI Service

- `GET /health`
- `POST /api/v1/analyze-video`
- `POST /internal/rag/query`
- `POST /api/v1/flywheel/run`

## Estado del proyecto

El proyecto está orientado a un TFG y combina una plataforma funcional con una arquitectura experimental de IA. La base estable está en la gestión de usuarios, publicaciones, análisis asíncrono, feed y consulta RAG. Las áreas más experimentales son la fusión de modelos de visión, el data flywheel y la evolución del agente RAG.

La actualización de stack se ha realizado hacia versiones modernas estables:

- Backend validado en Docker con Java 25.
- Frontend validado con `npm run lint`, `npm run build` y `npm audit`.
- Servicio de IA actualizado a Python 3.12 y dependencias recientes; se corrigió el conflicto entre OpenCV moderno y NumPy usando NumPy 2.x.

## Evolución técnica pendiente

- Probar Java 26 cuando Spring Boot lo soporte oficialmente.
- Probar Node 26 cuando entre en LTS.
- Migrar LangChain 0.3.x a LangChain 1.x con cambios de código, no solo de `requirements.txt`.
- Fijar una estrategia CPU-only para PyTorch en Docker y evitar descargas CUDA innecesarias en el servicio de IA.
- Revisar si `frontend/package-lock.json` y `ai-service/requirements.txt` deben dejar de estar ignorados para que las versiones exactas viajen siempre con el repositorio.
