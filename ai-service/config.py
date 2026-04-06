from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    # External APIs
    gemini_api_key: str = ""
    # Model for both AgentService and GeminiVisionService
    # gemini-1.5-flash: 15 RPM / 1500 RPD free tier (stable)
    # gemini-2.0-flash-exp: experimental, higher rate limits
    # gemini-2.0-flash-lite: limit=0 on free tier — do NOT use without billing
    gemini_model: str = "gemini-1.5-flash"

    # LLM services — set to false when API quota is 0
    agent_enabled: bool = True
    gemini_vision_enabled: bool = True
    # Call Vision at most every N frames to avoid quota exhaustion (0 = no limit)
    gemini_vision_frame_sample_rate: int = 2

    # Agent frame sampling: call LLM only every N frames (0 = every frame)
    # 30fps × sample_rate=30 → 1 agent call/sec — reduces 900 calls to ~30 per video
    agent_frame_sample_rate: int = 30

    # Security
    webhook_secret: str = "dev-secret-change-in-prod" 
    internal_secret: str = "dev-internal-secret-change-in-prod"

    # Java Backend
    java_callback_url: str = "http://172.18.0.1:8080/api/v1/analysis/webhook"

    # YOLO
    yolo_model_path: str = "./models/yolo11n-pose.pt"
    yolo_confidence_threshold: float = 0.5
    yolo_analysis_fps: float = 2.0

    # RF Position Classifier (Phase 5C)
    rf_model_path: str = "./models/bjj_pose_classifier.pkl"
    rf_label_mapping_path: str = "./models/label_mapping.json"

    # POC parity mode: execute the proven yolov8_service.py pipeline as a sidecar
    python_parity_mode: bool = True
    poc_python_dir: str = "/opt/poc-python"
    poc_python_bin: str = "python3"
    spring_poc_enabled: bool = False
    spring_poc_base_url: str = "http://localhost:8090"
    spring_poc_timeout_seconds: float = 300.0
    spring_poc_poll_interval_seconds: float = 2.0
    spring_poc_max_wait_seconds: float = 300.0

    # Roboflow (Phase 5C - Data Flywheel + Phase 5D Technique Classifier)
    roboflow_api_key: str = ""

    # Roboflow Technique Classifier — 5 classes: sweep, guard_pass, takedown, joint_lock, choke
    roboflow_technique_model_id: str = "bjjrecognition/rbflw-sample-zt6cg"
    roboflow_technique_version: int = 1
    roboflow_technique_enabled: bool = True
    # ~1 call/sec at 30fps; 2-min video → ~240 API calls
    roboflow_technique_sample_rate: int = 3

    # ChromaDB
    chroma_persist_directory: str = Field(
        default="./chroma_db",
        validation_alias=AliasChoices("CHROMA_PERSIST_DIRECTORY", "CHROMA_PERSIST_DIR"),
    )
    chroma_collection_name: str = "bjj_knowledge"

    # Embeddings (MUST match Java's 384-dim model)
    embedding_model_name: str = "sentence-transformers/all-MiniLM-L6-v2"

    # RAG
    rag_chunk_size: int = 500
    rag_chunk_overlap: int = 50
    rag_retrieval_k: int = 3

    # Agent
    agent_temperature: float = 0.3
    agent_max_iterations: int = 4

    # Multi-sport extensibility — load sport-specific logic module
    # Currently only "bjj" is implemented; future: "padel", "wrestling", etc.
    current_sport: str = "bjj"

    class Config:
        env_file = ".env"
        case_sensitive = False
        extra = "ignore"

def get_settings():
    return Settings()

settings = Settings()
