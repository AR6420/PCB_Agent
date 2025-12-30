from pydantic_settings import BaseSettings
from typing import Optional

class Settings(BaseSettings):
    # API Settings
    API_V1_STR: str = "/api/v1"
    PROJECT_NAME: str = "PCB Routing AI Agent"

    # Supabase Configuration (Primary Database)
    SUPABASE_URL: Optional[str] = None
    SUPABASE_KEY: Optional[str] = None

    # Database (Legacy/Fallback)
    DATABASE_URL: Optional[str] = None

    # Security
    SECRET_KEY: str = "your-secret-key-change-in-production"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30

    # Routing Engine Settings
    GRID_RESOLUTION: float = 0.1  # mm
    MAX_LAYERS: int = 16
    DEFAULT_TRACE_WIDTH: float = 0.1  # mm
    VIA_COST_MULTIPLIER: float = 10.0

    # Optimization Settings
    MAX_ITERATIONS: int = 1000
    POPULATION_SIZE: int = 50
    MUTATION_RATE: float = 0.1

    # File Upload
    MAX_FILE_SIZE: int = 50 * 1024 * 1024  # 50MB
    UPLOAD_DIR: str = "uploads"

    # WebSocket
    WEBSOCKET_URL: str = "ws://localhost:8000/ws"

    # Environment
    ENVIRONMENT: str = "development"
    DEBUG: bool = True

    # Connection Wizard Settings
    WIZARD_SESSION_TIMEOUT: int = 86400  # 24 hours in development
    WIZARD_MAX_SESSIONS: int = 100
    WIZARD_CLEANUP_INTERVAL: int = 3600  # 1 hour

    # LLM Settings (Local Ollama)
    OLLAMA_BASE_URL: str = "http://localhost:11434"
    PRIMARY_MODEL: str = "gpt-oss:120b"
    FALLBACK_MODELS: str = "codellama:7b,llama3.1:latest"

    # OpenRouter API Settings (Cloud-based LLM)
    OPENROUTER_API_KEY: Optional[str] = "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"
    OPENROUTER_BASE_URL: str = "https://openrouter.ai/api/v1"
    OPENROUTER_DEFAULT_MODEL: str = "tngtech/deepseek-r1t2-chimera:free"
    OPENROUTER_TIMEOUT: int = 300  # 5 minutes
    OPENROUTER_MAX_TOKENS: int = 16000

    # LangSmith Observability Settings
    LANGSMITH_API_KEY: Optional[str] = None
    LANGSMITH_PROJECT: str = "pcb-agent-connection-wizard"
    LANGSMITH_ENABLED: bool = True  # Enable/disable LangSmith tracing
    LANGSMITH_ENDPOINT: str = "https://api.smith.langchain.com"

    # Feature flag for coordinate-free LLM prompts (Priority 3 rollback capability)
    USE_COORDINATE_FREE_PROMPT: bool = True  # True=NEW (coordinate-free), False=OLD (rollback)

    # Collaboration Settings
    COLLABORATION_MAX_USERS: int = 10
    COLLABORATION_AUTOSAVE_INTERVAL: int = 30  # seconds
    COLLABORATION_SESSION_TIMEOUT: int = 24  # hours
    COLLABORATION_MESSAGE_BUFFER_SIZE: int = 100
    COLLABORATION_CURSOR_THROTTLE_MS: int = 100
    
    model_config = {
        "env_file": ".env",
        "case_sensitive": False,
        "extra": "allow"
    }

settings = Settings()