from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    # External APIs
    gemini_api_key: str = ""
    # Model for both AgentService and GeminiVisionService
    # gemini-1.5-flash: 15 RPM / 1500 RPD free tier (stable)
    # gemini-2.0-flash-exp: experimental, higher rate limits
    # gemini-2.0-flash-lite: limit=0 on free tier — do NOT use without billing
    gemini_model: str = "gemini-2.0-flash"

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

    # RF Position Classifier (Phase 5C)
    rf_model_path: str = "./models/bjj_pose_classifier.pkl"

    # Roboflow (Phase 5C - Data Flywheel + Phase 5D Technique Classifier)
    roboflow_api_key: str = ""

    # Roboflow Technique Classifier — 5 classes: sweep, guard_pass, takedown, joint_lock, choke
    roboflow_technique_model_id: str = "bjjrecognition/rbflw-sample-zt6cg"
    roboflow_technique_version: int = 1
    roboflow_technique_enabled: bool = True
    # ~1 call/sec at 30fps; 2-min video → ~240 API calls
    roboflow_technique_sample_rate: int = 3

    # ChromaDB
    chroma_persist_directory: str = "./chroma_db"
    chroma_collection_name: str = "bjj_knowledge"

    # Embeddings (MUST match Java's 384-dim model)
    embedding_model_name: str = "sentence-transformers/all-MiniLM-L6-v2"

    # RAG
    rag_chunk_size: int = 1000
    rag_chunk_overlap: int = 200
    rag_retrieval_k: int = 6

    # RAG retrieval score thresholds per intent
    rag_min_score_qa: float = 0.58
    rag_min_score_plan: float = 0.50
    rag_min_score_debug: float = 0.62
    rag_min_score_followup: float = 0.54

    # Agent
    agent_temperature: float = 0.3
    agent_max_iterations: int = 4

    # LLM provider: "gemini" | "ollama" | "groq"
    # "gemini" = cascade Gemini→Ollama→Groq; "ollama"/"groq" = use that provider directly
    llm_provider: str = "gemini"
    ollama_model: str = "gemma3:4b"
    # From Docker containers use host.docker.internal; from host use localhost
    ollama_base_url: str = "http://host.docker.internal:11434"
    groq_api_key: str = ""
    groq_model: str = "llama-3.3-70b-versatile"

    # Multi-sport extensibility — load sport-specific logic module
    # Currently only "bjj" is implemented; future: "padel", "wrestling", etc.
    current_sport: str = "bjj"

    # PoC parity / Spring wrapper modes (Phase 5 compatibility flags)
    python_parity_mode: bool = False
    spring_poc_enabled: bool = False
    spring_poc_base_url: str = ""
    spring_poc_timeout_seconds: float = 600.0
    spring_poc_poll_interval_seconds: float = 5.0
    spring_poc_max_wait_seconds: float = 600.0
    poc_python_dir: str = "/opt/poc-python"
    poc_python_bin: str = "python3"
    poc_subprocess_timeout_seconds: float = 900.0
    rf_label_mapping_path: str = "./models/label_mapping.json"
    yolo_analysis_fps: float = 5.0
    max_webhook_frames: int = 600
    raw_poc_json_log_path: str = "videos/raw-poc-json/raw-poc-results.jsonl"

    class Config:
        env_file = ".env"
        case_sensitive = False
        extra = "ignore"

def get_settings():
    return Settings()

settings = Settings()
