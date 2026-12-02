import os
from pydantic import field_validator
from pydantic_settings import BaseSettings
from typing import List, Optional

_DEV_DEFAULT_SECRET = "super-secret-production-quality-jwt-key-change-in-prod-intervyou-2025"


class Settings(BaseSettings):
    PROJECT_NAME: str = "IntervYou - AI Interview Preparation Platform"
    API_V1_STR: str = "/api"
    ENVIRONMENT: str = "development"
    DEBUG: bool = False
    SECRET_KEY: str = _DEV_DEFAULT_SECRET
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 7  # 7 days

    # CORS
    FRONTEND_URL: Optional[str] = None
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000"

    # Database (SQLite locally, PostgreSQL on Render via DATABASE_URL)
    DATABASE_URL: str = "sqlite:///./intervyou.db"

    @field_validator("DATABASE_URL", mode="before")
    @classmethod
    def normalize_database_url(cls, value: str) -> str:
        # Render / Heroku style postgres:// URLs must be postgresql:// for SQLAlchemy 2.0
        if isinstance(value, str) and value.startswith("postgres://"):
            return value.replace("postgres://", "postgresql://", 1)
        return value

    def get_cors_origins(self) -> List[str]:
        origins = [o.strip().rstrip("/") for o in self.CORS_ORIGINS.split(",") if o.strip()]
        if self.FRONTEND_URL:
            frontend = self.FRONTEND_URL.strip().rstrip("/")
            if frontend and frontend not in origins:
                origins.append(frontend)
        return [o for o in origins if o != "*"]

    @property
    def is_production(self) -> bool:
        return self.ENVIRONMENT.lower() in {"production", "prod"}
    
    # Firebase Admin Configuration
    FIREBASE_PROJECT_ID: Optional[str] = None
    FIREBASE_SERVICE_ACCOUNT_PATH: Optional[str] = None
    FIREBASE_SERVICE_ACCOUNT_JSON: Optional[str] = None

    # AI Configuration
    # If DEMO_MODE is true or no API key is provided, the platform uses rich intelligent mock evaluators
    DEMO_MODE: bool = True
    AI_PROVIDER: str = "gemini"  # "gemini" or "openai"
    GEMINI_API_KEY: Optional[str] = None
    OPENAI_API_KEY: Optional[str] = None
    
    # Uploads
    UPLOAD_DIR: str = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "uploads")
    MAX_UPLOAD_SIZE_BYTES: int = 10 * 1024 * 1024  # 10 MB
    
    class Config:
        env_file = ".env"
        extra = "allow"

settings = Settings()

# Ensure uploads directory exists
os.makedirs(settings.UPLOAD_DIR, exist_ok=True)

# Auto-detect if API key is present: if GEMINI_API_KEY or OPENAI_API_KEY is given, DEMO_MODE can be False unless explicitly set
if os.getenv("DEMO_MODE") is None:
    if settings.GEMINI_API_KEY or settings.OPENAI_API_KEY:
        settings.DEMO_MODE = False
