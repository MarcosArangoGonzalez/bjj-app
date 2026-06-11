"""
FastAPI application entry-point for the BJJ AI Service.

Phase 5C: Maximum precision with YOLO + RF + Gemini Vision + Data Flywheel.

Endpoints
---------
GET  /health                   — liveness probe
POST /api/v1/analyze-video     — accept video URL, process in background, webhook results (202)
POST /api/v1/flywheel/run      — manual trigger for Data Flywheel vectorization (202, ADMIN)
"""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv

# Load environment variables first
load_dotenv()

from config import get_settings
from routers import analysis, rag, rag_v2

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Application lifecycle (service initialization)
# ---------------------------------------------------------------------------

@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Initialize AI services on startup.

    Phase 5C services:
    - GeometryService: Joint angle calculations
    - YoloService: YOLOv11-pose detection
    - RFPositionService: Random Forest position classifier (95.6% accuracy)
    - GeminiVisionService: Gemini 2.0 Flash vision fallback for Gi techniques
    - RagService: ChromaDB + HuggingFace embeddings
    - AgentService: LangChain agent with Gemini 2.0 Flash
    - FlywheelService: Automated vectorization + Roboflow hard example upload

    Data Flywheel runs automatically via APScheduler (cron 2:00 AM daily).
    """
    logger.info("BJJ AI Service starting up.")

    settings = get_settings()
    app.state.settings = settings

    from services.rag_service import RagService
    from services.flywheel_service import FlywheelService

    app.state.rag_service = RagService(settings)
    logger.info("✓ RagService initialized (ChromaDB: %s)", settings.chroma_persist_directory)

    # F: Seed reference knowledge — always runs (delete+upsert is idempotent)
    try:
        from services.rag_seed import seed_quality_documents
        seeded = seed_quality_documents(app.state.rag_service)
        logger.info("✓ RAG seed documents loaded: %d reference chunks", seeded)
    except Exception as _seed_exc:
        logger.warning("⚠️  RAG seed failed (non-fatal): %s", _seed_exc)

    from services.agent_graph_service import AgentGraphService
    app.state.agent_graph_service = AgentGraphService(app.state.rag_service, settings)
    logger.info("✓ AgentGraphService initialized (Phase 5D intelligent knowledge system)")

    app.state.flywheel_service = FlywheelService(
        rag_service=app.state.rag_service,
        settings=settings
    )
    logger.info("✓ FlywheelService initialized (vectorization + Roboflow upload)")

    # POC parity mode restores the architecture that was already working:
    # FastAPI receives requests/webhooks, while the actual frame analysis is
    # delegated to the proven Flask/PoC pipeline mounted under /opt/poc-python.
    if settings.python_parity_mode:
        logger.info(
            "✓ Python parity mode enabled — skipping Phase 5C service initialization and using PoC pipeline at %s",
            settings.poc_python_dir,
        )
        yield
        logger.info("BJJ AI Service shutting down (POC parity mode).")
        return

    # Import services (deferred to avoid circular imports)
    from services.geometry_service import GeometryService
    from services.yolo_service import YoloService
    from services.rf_position_service import RFPositionService
    from services.gemini_vision_service import GeminiVisionService
    from services.agent_service import AgentService

    # Initialize services
    app.state.geometry_service = GeometryService()
    logger.info("✓ GeometryService initialized")

    app.state.yolo_service = YoloService(
        model_path=settings.yolo_model_path,
        confidence_threshold=settings.yolo_confidence_threshold
    )
    logger.info("✓ YoloService initialized (model: %s)", settings.yolo_model_path)

    app.state.rf_service = RFPositionService(
        model_path=settings.rf_model_path
    )
    if app.state.rf_service.is_available:
        logger.info("✓ RFPositionService initialized (95.6%% accuracy, 18 classes)")
    else:
        logger.warning("✗ RFPositionService unavailable - RF predictions disabled")

    app.state.vision_service = GeminiVisionService()
    if app.state.vision_service.is_available:
        logger.info("✓ GeminiVisionService initialized (%s)", settings.gemini_model)
    else:
        logger.warning("⚠️  GeminiVisionService unavailable - Vision fallback disabled")

    from services.roboflow_technique_service import RoboflowTechniqueService
    app.state.technique_service = RoboflowTechniqueService()
    if app.state.technique_service.is_available:
        logger.info(
            "✓ RoboflowTechniqueService initialized (%s/v%d)",
            settings.roboflow_technique_model_id,
            settings.roboflow_technique_version,
        )
    else:
        logger.warning("⚠️  RoboflowTechniqueService unavailable — technique classification disabled")

    app.state.agent_service = AgentService(app.state.rag_service, settings)
    logger.info("✓ AgentService initialized (LangChain + %s)", settings.gemini_model)

    from apscheduler.schedulers.asyncio import AsyncIOScheduler
    scheduler = AsyncIOScheduler()

    async def scheduled_vectorization():
        """Wrapper for scheduled vectorization task."""
        logger.info("[Scheduler] Running automated vectorization (2:00 AM daily)")
        result = await app.state.flywheel_service.run_vectorization()
        logger.info(
            f"[Scheduler] Vectorization completed — "
            f"processed={result['processed']}, failed={result['failed']}"
        )

    scheduler.add_job(
        scheduled_vectorization,
        trigger="cron",
        hour=2,
        minute=0,
        id="flywheel_vectorization"
    )
    scheduler.start()
    app.state.scheduler = scheduler
    logger.info("✓ APScheduler started (vectorization: daily at 2:00 AM)")

    logger.info("🚀 All AI services initialized successfully (Phase 5C)")

    yield

    # Shutdown
    logger.info("BJJ AI Service shutting down.")
    if hasattr(app.state, 'scheduler'):
        app.state.scheduler.shutdown()
        logger.info("✓ APScheduler stopped")


# ---------------------------------------------------------------------------
# App factory
# ---------------------------------------------------------------------------

app = FastAPI(
    title="BJJ AI Service",
    description=(
        "Phase 5C: Maximum precision with YOLO + RF + Gemini Vision + Data Flywheel. "
        "YOLO → RF → Geometry → Vision Fallback → RAG → LangChain Agent → Webhook."
    ),
    version="5.0.0-phase5c",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*", "http://172.17.0.1", "http://172.17.0.1:8080"],
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)


@app.middleware("http")
async def log_raw_body(request: Request, call_next):
    """
    Diagnostic middleware: logs raw request body BEFORE Pydantic touches it.
    Starlette caches the body after the first read, so the route handler
    can still read it normally via the Pydantic model parameter.
    """
    if request.url.path == "/api/v1/analyze-video" and request.method == "POST":
        body = await request.body()  # caches in request._body
        logger.info(
            "[DiagMiddleware] %s %s — Content-Type: %s — body (%d bytes): %s",
            request.method, request.url.path,
            request.headers.get("content-type", "MISSING"),
            len(body),
            body[:500].decode("utf-8", errors="replace") if body else "EMPTY"
        )
    return await call_next(request)

# Include routers
app.include_router(analysis.router)
app.include_router(rag.router)
app.include_router(rag_v2.router)


# ---------------------------------------------------------------------------
# Health check
# ---------------------------------------------------------------------------

@app.get("/health", tags=["ops"])
async def health():
    """Liveness probe for Docker health-checks and load-balancers."""
    settings = get_settings()
    return {
        "status": "healthy",
        "service": "bjj-ai-service",
        "phase": "poc-parity" if settings.python_parity_mode else "5C",
        "pipeline_mode": "spring_poc_wrapper" if settings.spring_poc_enabled else (
            "python_sidecar_wrapper" if settings.python_parity_mode else "phase5c"
        ),
        "spring_poc_enabled": settings.spring_poc_enabled,
        "spring_poc_base_url": settings.spring_poc_base_url,
    }


# ---------------------------------------------------------------------------
# Data Flywheel endpoints (Phase 5C)
# ---------------------------------------------------------------------------

@app.post("/api/v1/flywheel/run", status_code=202, tags=["flywheel"])
async def trigger_flywheel():
    """
    Manual trigger for Data Flywheel vectorization process.

    ADMIN endpoint — runs vectorization immediately in background.

    Process:
    1. Fetch publications pending vectorization from Java
    2. Vectorize each publication → ChromaDB
    3. Mark publications as vectorized in Java

    Returns 202 Accepted immediately. Process runs in background.

    Security: Consider adding authentication/authorization in production.
    """
    import asyncio

    async def run_flywheel_task():
        """Background task for flywheel vectorization."""
        logger.info("[Flywheel] Manual trigger — starting vectorization")
        result = await app.state.flywheel_service.run_vectorization()
        logger.info(
            f"[Flywheel] Manual trigger completed — "
            f"processed={result['processed']}, failed={result['failed']}"
        )

    # Run in background
    asyncio.create_task(run_flywheel_task())

    return {
        "status": "accepted",
        "message": "Data Flywheel vectorization started in background"
    }
