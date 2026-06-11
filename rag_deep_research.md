# Mejora del RAG agentico en bjj-app

## Executive summary

El estado actual de `bjj-app` ya contiene varias piezas valiosas para llegar a un RAG agentico serio: un `RagService` con Chroma persistente y embeddings `all-MiniLM-L6-v2`, indexacion basica de publicaciones y bloques temporales, un `AgentGraphService` con clasificacion de intencion, recuperacion, generacion, evaluacion, reescritura y una ruta especifica para depuracion de video, ademas de una tuberia de analisis de video que ya genera `combat_story`, `visuals`, `confidence`, `start_timestamp`, `duration` y feedback heuristico por frame.

El principal problema no es falta total de RAG, sino desalineacion entre evidencia generada y evidencia indexada. El analisis de video produce senales ricas, pero el indice vectorial actual todavia guarda evidencia demasiado delgada para sostener respuestas trazables, planes de entrenamiento y depuracion temporal precisa.

La recomendacion es evolucionar hacia un RAG agentico orientado a evidencia con cuatro cambios estructurales:

- Unificar todo en una capa de `EvidenceUnit` multimodal.
- Introducir recuperacion con score, umbrales y politicas por intencion.
- Separar agentes por caso de uso: QA tecnica, planificacion de entrenamiento y depuracion de video.
- Consolidar un adaptador de modelos local/remoto para alternar entre Gemini, Groq y Ollama con fallback explicito.

La implementacion mas rentable no pasa por rehacer el sistema, sino por endurecer y conectar lo que ya existe: enriquecer metadatos, ampliar `RagSource`, mover la depuracion de video de contexto ad hoc a contexto indexado, reservar los LLM remotos para tareas de mayor complejidad o verificacion, y dejar que local/remoto compitan bajo una politica explicita de routing.

## Estado actual del sistema y diagnostico tecnico

El README define `bjj-app` como una aplicacion para analizar videos de Brazilian Jiu-Jitsu, extraer informacion tecnica, etiquetar, buscar y consultar mediante un tutor RAG. Tambien documenta endpoints principales, variables relevantes y modo de paridad con el PoC anterior. Eso confirma que la intencion del proyecto no es solo analizar video, sino cerrar el ciclo:

```text
ingestion -> structuring -> retrieval -> answer -> reuse
```

A nivel de recuperacion, `RagService` usa embeddings normalizados, `chromadb.PersistentClient`, `Chroma` persistente y chunking PDF inicial. Tambien indexa publicaciones como documento maestro y bloques asociados a `publication_id`. Sin embargo, `retrieve()` y `query_documents()` se apoyan en `similarity_search`, historicamente sin score explicito, con fallback agresivo a busqueda no filtrada y con un contrato de fuente todavia limitado.

A nivel agentico, `AgentGraphService` ya es una base solida. Tiene `GraphState`, clasificacion de intencion por reglas, cache de embeddings, generador con prompt de profesor experto, evaluador combinado de relevancia y grounding, reescritor defensivo, resumen de sesion y un `Technique Debugger` con gate estricto que exige publicacion vectorizada, `combat_story` y `joint_angles`.

La tuberia de video refuerza el diagnostico. `analysis.py` ya resuelve video local/remoto, ejecuta analisis asincrono, calcula posiciones, transiciones, geometria, `visuals`, `feedback`, `combat_story` y `primary_detected_class`, y envia el resultado al backend por webhook. El agregador produce bloques con `category`, `technique`, `label`, `status`, `description`, `visuals`, `confidence`, `start_timestamp` y `duration`. Esa riqueza todavia no se refleja por completo en el vector store.

## Resumen de brechas

| Area | Estado actual | Brecha critica | Impacto |
|---|---|---|---|
| Recuperacion | Similarity search y filtros basicos | Faltan scores, umbrales y normalizacion fuerte | Grounding debil |
| Metadatos | Master + block docs | Faltan visuales, descripcion, contexto vecino, confianza y tags | Baja precision |
| Agentes | Grafo existente | Generador demasiado generalista | Salidas poco controlables |
| Video | Combat story y timestamps generados | Evidencia temporal no indexada a nivel suficiente | Debug suboptimo |
| LLM routing | Cascada planteada | Falta politica unificada de coste, latencia y fallback | Robustez impredecible |
| Fuentes | Sources minimas | Falta `RagSource` ampliado | Trazabilidad limitada |

## Arquitectura objetivo

La arquitectura objetivo deberia ser la de un orquestador de tareas con herramientas internas, no la de un unico chat con retrieval.

```mermaid
flowchart LR
    A[Frontend / Studio / Tutor] --> B[Backend Spring Boot]
    B --> C[AI Orchestrator]
    C --> D[Intent Router]
    D --> E[QA tecnica]
    D --> F[Planificador]
    D --> G[Depurador de video]

    C --> H[Retrieval Service]
    H --> I[Vector Store Chroma]
    H --> J[Metadata Store PostgreSQL]
    H --> K[Publication Story API]

    C --> L[LLM Adapter]
    L --> M[Local LLM via Ollama]
    L --> N[Gemini]
    L --> O[Groq]

    G --> P[Video Evidence Builder]
    P --> I
    P --> J

    E --> Q[Verifier / Grounding Judge]
    F --> Q
    G --> Q

    Q --> R[RagSource Builder]
    R --> A
```

El orquestador no deberia generar directamente. Primero selecciona intencion, despues decide que evidencia necesita, que proveedor LLM conviene y que esquema de salida debe cumplir.

Politica inicial de proveedor:

- `local first` para reformulacion, clasificacion, resumen de sesion y borradores.
- `remote preferred` para verificacion, generacion final delicada y razonamiento multimodal.
- fallback cruzado cuando el proveedor principal falle, llegue a cuota o supere latencia.
- `strict evidence mode` cuando el usuario pida grounding duro o el score sea bajo.

Todas las rutas deben trabajar con una abstraccion comun: `EvidenceUnit`.

```mermaid
flowchart TD
    A[Upload / Publication completed] --> B[Enrichment pipeline]
    B --> C[Extract master publication summary]
    B --> D[Extract combat_story blocks]
    B --> E[Extract timestamp windows]
    B --> F[Extract PDF chunks]
    D --> G[Add visuals, tags, confidence, context links]
    E --> G
    F --> G
    C --> G
    G --> H[Robust IDs + metadata normalization]
    H --> I[Chroma indexing]
    H --> J[PostgreSQL evidence catalog]
    I --> K[Scored retrieval]
    J --> K
    K --> L[Agent-specific generation]
    L --> M[Verifier + RagSource]
```

No conviene reemplazar `AgentGraphService`; conviene convertirlo en el orquestador principal y dividir sus nodos de generacion por tarea:

- `GeneratorTechnicalQA`
- `GeneratorTrainingPlan`
- `GeneratorVideoDebug`

El `Technique Debugger` no deberia fabricar un video doc ad hoc solo en tiempo de consulta. Debe recuperar bloques ya indexados con timestamps y contexto anterior/siguiente.

## Diseno de datos, metadatos e indexacion

La mejora de metadatos es la pieza con mayor retorno. El analisis de video ya produce mas informacion de la que el RAG esta aprovechando.

| Dimension | Esquema actual | Esquema propuesto |
|---|---|---|
| Unidad indexada | `master` + `block` | `evidence_unit` multimodal |
| Texto | titulo, tecnica, tags, combat story resumido | texto principal + descripcion + contexto anterior/posterior |
| Identidad | `pub_{id}_master`, `pub_{id}_block_{index}` | `ev:{sourceType}:{publicationId}:{segmentType}:{startMs}-{endMs}:{sha8}` |
| Temporalidad | `start_timestamp`, `duration` | `start_ms`, `end_ms`, `neighbor_prev_id`, `neighbor_next_id` |
| Visuales | no indexados suficientemente | `visuals[]`, `pose_summary`, `geometry_reasoning[]` |
| Confianza | parcial o ausente | `confidence`, `confidence_source`, `fusion_source` |
| Taxonomia | `category`, `technique`, `tag_names` | normalizacion, aliases y detected classes |
| Curacion | `curated`, `status`, `source_type` | `curated`, `review_state`, `evidence_grade` |
| Provenance | `publication_id`, `title` | source url, page, frame, timestamp, checksum, embedding version |
| Recuperacion | similitud + filtros basicos | score, umbrales y re-ranking por intencion |

### Contrato propuesto de `EvidenceUnit`

```ts
type EvidenceUnit = {
  evidenceId: string;
  publicationId: string;
  sourceType: "video" | "pdf" | "publication" | "annotation" | "plan";
  modality: "text" | "video_block" | "pdf_chunk" | "summary";
  segmentType: "master" | "combat_story_block" | "timestamp_window" | "pdf_chunk";
  text: string;
  description?: string;
  visuals?: string[];
  contextPrev?: string;
  contextNext?: string;
  title?: string;
  category?: string;
  technique?: string;
  primaryDetectedClass?: string;
  tags?: string[];
  startMs?: number;
  endMs?: number;
  frameIndex?: number;
  confidence?: number;
  confidenceSource?: string;
  sourceUrl?: string;
  page?: number;
  curated?: boolean;
  createdAt?: string;
  embeddingVersion: string;
  metadataVersion: string;
};
```

### IDs robustos y normalizacion

IDs recomendados:

- Publicacion: `pub:{id}`
- Evidencia: `ev:{sourceType}:{publicationId}:{segmentType}:{startMs}-{endMs}:{sha8}`
- Checksum del contenido canonico para reindexacion idempotente.
- `metadata_version` y `embedding_version` para migraciones seguras.

Normalizacion minima:

```python
def normalize_filter(value: str | None) -> str | None:
    if not value:
        return None
    value = value.strip().lower()
    aliases = {
        "armbar": "armbar",
        "llave recta de brazo": "armbar",
        "triangle choke": "triangle",
        "triangulo": "triangle",
        "guardia cerrada": "closed_guard",
        "closed guard": "closed_guard",
    }
    return aliases.get(value, value)
```

## Recuperacion con score y umbrales

El cambio mas importante en `RagService` es usar recuperacion con score y politicas explicitas. La logica recomendada:

1. Normalizar filtros.
2. Recuperar candidatos por modalidad.
3. Unir candidatos y reordenar.
4. Aplicar umbral por intencion.
5. Si el umbral no se cumple, degradar con una politica explicita.

| Intencion | Umbral inicial | Regla |
|---|---:|---|
| QA tecnica | 0.58 | si no hay 2 evidencias por encima, insuficiencia |
| Plan de entrenamiento | 0.50 | mas recall, exigir objetivo + contexto |
| Video debug | 0.62 | exigir evidencia del video y referencia |
| Follow-up conversacional | 0.54 | mas flexibilidad con `session_summary` |

Estos numeros deben calibrarse con evaluacion, pero deben existir como parametros desde el principio.

## RagSource ampliado

Contrato recomendado:

| Campo | Tipo | Uso |
|---|---|---|
| `evidenceId` | string | clave unica |
| `publicationId` | string | navegar a publicacion |
| `title` | string | mostrar origen |
| `sourceType` | string | iconografia/filtro |
| `segmentType` | string | PDF, video, resumen |
| `timestampStartMs` | number | deep-link a video |
| `timestampEndMs` | number | acotar reproduccion |
| `page` | number | deep-link a PDF |
| `technique` | string | badge tecnico |
| `category` | string | agrupacion |
| `relevanceScore` | number | transparencia/debug |
| `confidence` | number | depuracion tecnica |
| `visuals` | string[] | microexplicaciones |
| `evidenceText` | string | cita corta |
| `contextPrev` | string | continuidad |
| `contextNext` | string | continuidad |
| `sourceUrl` | string | navegacion |
| `isPrimaryEvidence` | boolean | destacar fuente principal |

## Funcionalidades principales

### Preguntas tecnicas grounded

Endpoint recomendado:

| Endpoint | Metodo | Entrada | Salida |
|---|---|---|---|
| `/api/v2/rag/ask` | POST | `query`, `publicationIds?`, `category?`, `technique?`, `sessionId?`, `strictGrounding?` | `answer`, `sources[]`, `confidence`, `warnings[]`, `sessionSummary`, `agentMetrics?` |

Prompt base:

```text
Sistema:
Eres un instructor experto de Brazilian Jiu-Jitsu. Debes responder SOLO con base en la evidencia recuperada.

Reglas obligatorias:
- Usa unicamente la informacion de las evidencias.
- Si una afirmacion no esta sustentada por la evidencia, no la incluyas.
- Si falta informacion, di exactamente: "No tengo informacion suficiente en la base de conocimiento actual."
- Explica con claridad pedagogica, pero sin inventar detalles.
- Relaciona la respuesta con fragmentos y timestamps/paginas cuando existan.
- Prioriza primero el video del alumno y despues las fuentes de referencia.
- Devuelve JSON con answer, key_points, source_links e insufficient_information.
```

### Planes de entrenamiento personalizados

Endpoint recomendado:

| Endpoint | Metodo | Entrada | Salida |
|---|---|---|---|
| `/api/v2/rag/training-plan` | POST | `goal`, `experienceLevel`, `giNoGi`, `daysPerWeek`, `minutesPerSession`, `competitionDate?`, `limitations?`, `preferredPublications?` | `plan`, `microcycles[]`, `sessions[]`, `tips[]`, `progressChecks[]`, `sources[]`, `confidence` |

Prompt base:

```text
Sistema:
Eres un coach de BJJ. Debes construir un plan de entrenamiento personalizado y grounded en las fuentes recuperadas.

Reglas:
- No propongas contenidos no apoyados por evidencia.
- Organiza el plan por semanas y sesiones.
- En cada sesion indica objetivo, drills, sparring dirigido, duracion y criterio de progreso.
- Incluye tips concretos y senal de cuando modificar el plan.
- Si faltan datos del usuario o evidencia, indicalo explicitamente.
```

### Depuracion tecnica de video

Endpoint recomendado:

| Endpoint | Metodo | Entrada | Salida |
|---|---|---|---|
| `/api/v2/rag/video-debug` | POST | `publicationId`, `query?`, `focusTechnique?`, `strictGrounding?`, `includeReferenceSources?` | `summary`, `timelineFeedback[]`, `topCorrections[]`, `referenceDrills[]`, `sources[]`, `confidence`, `warnings[]` |

El depurador debe operar sobre:

- bloques del propio video del usuario;
- ventanas temporales vecinas;
- referencias tecnicas de PDF/publicaciones curadas.

Prompt base:

```text
Sistema:
Eres un analista tecnico de BJJ. Vas a depurar la tecnica de un video concreto usando SOLO:
1) los bloques del propio video,
2) sus timestamps,
3) la evidencia de referencia recuperada.

Reglas:
- Prioriza el video del usuario como evidencia principal.
- Identifica errores observables y corrigelos con instrucciones accionables.
- Para cada correccion vincula que se ve, timestamp, por que importa y que hacer diferente.
- Si no puedes verificar visualmente un detalle, dilo.
- No inventes biomecanica ni posiciones no presentes.
```

## Cambios concretos de codigo

### `rag_service.py`

Objetivo: tipar la recuperacion y devolver score, fuente y metadatos ricos.

```python
@dataclass
class RetrievalHit:
    doc: Document
    score: float
    source_type: str
    evidence_id: str
```

Cambios esperados:

- `query_documents(..., min_score: float | None = None) -> list[RetrievalHit]`
- uso de `similarity_search_with_relevance_scores`
- filtro por umbral
- deduplicacion por `evidence_id`
- orden por score + curated + modalidad relevante para la intencion

### `build_master_document()` y `build_block_documents()`

Objetivo: indexar lo que el pipeline ya sabe.

Campos nuevos recomendados:

- `evidence_id`
- `source_type`
- `description`
- `visuals`
- `confidence`
- `primary_detected_class`
- `start_ms`
- `end_ms`
- `context_prev`
- `context_next`
- `metadata_version`
- `embedding_version`

### `agent_graph_service.py`

Objetivo: convertir el grafo en orquestador de agentes especializados.

Cambios:

- `_build_rag_sources(hits)`
- `_intent_threshold(intent)`
- generadores separados para QA, training plan y video debug
- respuestas estructuradas por tarea
- verifier con grounding y citas

### `analysis.py`

Objetivo: vectorizar automaticamente al completar analisis.

Propuesta:

- al terminar webhook de analisis, llamar a un indexador idempotente;
- si falla la indexacion, registrar warning sin romper el analisis;
- marcar `vectorized` solo cuando la indexacion haya sido exitosa;
- evitar depender de backfill manual para que el RAG este actualizado.

## Estrategia de pruebas

Validacion por capas:

### Recuperacion

- normalizacion de filtros;
- indexacion idempotente;
- recall por intencion y modalidad;
- exactitud de timestamps.

### Generacion grounded

- cada afirmacion relevante debe tener fuente;
- deteccion de afirmaciones no soportadas;
- comportamiento correcto sin evidencia suficiente.

### Planificacion

- coherencia con objetivo;
- respeto de restricciones;
- progresion temporal sensata;
- trazabilidad de cada bloque a evidencia.

### Video debug

- precision de timestamps;
- utilidad de correcciones;
- separacion entre observado y recomendado;
- consistencia entre evidencia propia y referencia externa.

## Metricas recomendadas

| Metrica | Definicion | Objetivo inicial |
|---|---|---:|
| `retrieval_hit_rate@k` | evidencia correcta en top-k | > 0.85 |
| `grounded_answer_rate` | respuestas sin afirmaciones no soportadas | > 0.80 |
| `hallucination_rate` | respuestas con afirmacion no soportada | < 0.10 |
| `source_link_coverage` | afirmaciones con fuente enlazada | > 0.90 |
| `debug_timestamp_precision` | correcciones en ventana correcta | > 0.80 |
| `plan_constraint_satisfaction` | planes que respetan restricciones | > 0.90 |
| `fallback_success_rate` | resuelto tras caida del proveedor principal | > 0.95 |
| `p95_latency_remote` | latencia p95 remoto | < 8 s |
| `p95_latency_local` | latencia p95 local | < 5 s |

## Plan de migracion incremental

| Fase | Tarea | Horas estimadas |
|---|---|---:|
| Base | normalizacion de filtros, retrieval con scores, umbrales configurables | 10 |
| Base | ampliacion de metadatos e IDs robustos | 14 |
| Base | `RagSource` ampliado | 8 |
| Funcional | generador especifico para QA tecnica | 8 |
| Funcional | planificador estructurado | 12 |
| Funcional | depurador tecnico por timestamps | 14 |
| Infra | adaptador LLM local/remoto + fallback | 12 |
| Infra | auto-indexacion post-analisis | 8 |
| Calidad | dataset de evaluacion y metricas automaticas | 16 |
| Calidad | tests end-to-end con videos/PDFs reales | 18 |
| Documentacion | README, contratos API y guias operativas | 6 |

Estimacion total realista: 126 horas.

## Secuencia recomendada

1. Endurecer recuperacion e indexacion.
2. Ampliar `sources`.
3. Activar QA tecnica con grounding duro.
4. Implementar planificador.
5. Implementar video debugger.
6. Cerrar routing de LLMs y evaluacion automatica.

## Open questions y limitaciones

La principal limitacion es que el rediseño se apoya en el estado actual de `bjj-app` y en la continuidad documentada con el PoC, pero no sustituye una auditoria completa del repositorio PoC. Aun asi, la conclusion operativa es clara: no falta una idea de RAG, falta convertir el conocimiento ya generado por el sistema en una capa de evidencia mas rica, medible y citable.

Si se hace eso primero, el salto a un RAG agentico con LLMs locales/remotos y agentes especializados sera incremental, no traumatico.
