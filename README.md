# Sistema de ficheros de contexto — BJJ App

## Estructura
```
CLAUDE.md                ← Siempre. Fuente de verdad única. (61 líneas)
context/
├── java.md              ← Sesiones Java únicamente
└── python.md            ← Sesiones Python únicamente
phases/
├── 5A.md                ← Eliminar LangChain4j de Java
├── 5B.md                ← RAG Agent en Python
├── 5C.md                ← Long-Context + Data Flywheel
└── 5D.md                ← Tests + experimento comparativo
memory/
└── tfg.md               ← Redacción de la memoria
```

## Regla de oro
**Cargar solo lo necesario.** Cada token de contexto innecesario
es ruido que degrada la calidad de las respuestas.

## Qué cargar por tipo de sesión
| Tarea | Ficheros | Tokens aprox. |
|-------|---------|---------------|
| Bug fix Java | `CLAUDE.md` + `context/java.md` | ~2K |
| Bug fix Python | `CLAUDE.md` + `context/python.md` | ~2K |
| Phase 5A | + `phases/5A.md` | ~3K |
| Phase 5B | + `phases/5B.md` | ~3K |
| Phase 5C | + `phases/5C.md` | ~3K |
| Phase 5D | + `context/java.md` + `context/python.md` + `phases/5D.md` | ~4K |
| Memoria TFG | `CLAUDE.md` + `memory/tfg.md` | ~2K |

## Flujo por sesión
```
1. Nueva sesión Claude Code (Opus 4.6 para arquitectura, Sonnet 4.6 para implementación)
2. Primer mensaje: "Lee @CLAUDE.md y @phases/5X.md"
3. Esperar confirmación de lectura
4. Una tarea principal por sesión
5. Al terminar: "Actualiza @CLAUDE.md marcando [tarea] como completada"
6. Cerrar — no arrastrar contexto entre sesiones
```

## Dependencias entre fases
```
5A → 5B → 5C → 5D
```
5A y 5B se pueden trabajar en ramas git paralelas.
5C requiere 5B (AgentService para el toggle).
5D requiere todo lo anterior.

## Señales de que la sesión va mal
```
Agente mezcla Java y Python    → cerrar, reabrir con solo los ficheros de esa capa
Sesión >20 mensajes sin terminar → dividir en dos sesiones más pequeñas
Agente pide más contexto       → dar SOLO lo que pide
```

## Desarrollo

### Script único

Usa [scripts/dev.sh](/home/marcos/Escritorio/TFG/pa/bjj-app/scripts/dev.sh) para los flujos normales:

```bash
./scripts/dev.sh infra-up
./scripts/dev.sh infra-down
./scripts/dev.sh frontend-up
./scripts/dev.sh frontend-down
./scripts/dev.sh parity-up
./scripts/dev.sh parity-down
./scripts/dev.sh status
./scripts/dev.sh health
```

### Modos recomendados

Infra Docker base:

```bash
./scripts/dev.sh infra-up
```

Paridad actual end-to-end:

```bash
./scripts/dev.sh parity-up
```

Eso levanta:
- `postgres` + `backend` en Docker
- `ai-service` actual en `:8082`
- montaje del POC en `/opt/poc-python` para `python_parity_mode`

Parar la paridad:

```bash
./scripts/dev.sh parity-down
```

### Docker manual

Limpieza:

```bash
docker system prune -f
```

Build paralelo:

```bash
DOCKER_BUILDKIT=1 docker compose build --parallel
```

Compose base:

```bash
docker compose up -d --remove-orphans
docker compose logs -f backend
```
