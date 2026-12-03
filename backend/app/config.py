import os
from pydantic import field_validator
from pydantic_settings import BaseSettings
from typing import List, Optional, Tuple

_DEV_DEFAULT_SECRET = "super-secret-production-quality-jwt-key-change-in-prod-intervyou-2025"
_BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_ENV_FILE_PATH = os.path.join(_BACKEND_DIR, ".env")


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
        if not isinstance(value, str):
            return value
        # Render / Heroku style postgres:// URLs must be postgresql:// for SQLAlchemy 2.0
        if value.startswith("postgres://"):
            return value.replace("postgres://", "postgresql://", 1)
        # Anchor default relative SQLite DB to backend/ directory regardless of CWD
        if value == "sqlite:///./intervyou.db":
            db_path = os.path.join(_BACKEND_DIR, "intervyou.db").replace(os.sep, "/")
            return f"sqlite:///{db_path}"
        return value

    def get_cors_origins(self) -> List[str]:
        origins = [o.strip().rstrip("/") for o in self.CORS_ORIGINS.split(",") if o.strip()]
        if self.FRONTEND_URL:
            frontend = self.FRONTEND_URL.strip().rstrip("/")
            if frontend and not frontend.startswith(("http://", "https://")):
                frontend = f"https://{frontend}"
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
    # Real AI mode is default (DEMO_MODE=False). Set DEMO_MODE=True only for offline hardcoded mock mode.
    DEMO_MODE: bool = False
    AI_PROVIDER: str = "gemini"  # gemini | openai | groq | openrouter | anthropic | custom
    AI_MODEL: Optional[str] = None
    GEMINI_API_KEY: Optional[str] = None
    GOOGLE_API_KEY: Optional[str] = None
    OPENAI_API_KEY: Optional[str] = None
    GROQ_API_KEY: Optional[str] = None
    OPENROUTER_API_KEY: Optional[str] = None
    ANTHROPIC_API_KEY: Optional[str] = None
    OPENAI_BASE_URL: Optional[str] = None

    def get_server_ai_credentials(self) -> Tuple[Optional[str], Optional[str], Optional[str], Optional[str]]:
        """Return (provider, api_key, model, base_url) from server environment configuration."""
        provider = (self.AI_PROVIDER or "gemini").strip().lower()
        key_map = {
            "gemini": (self.GEMINI_API_KEY or self.GOOGLE_API_KEY or "").strip() or None,
            "openai": (self.OPENAI_API_KEY or "").strip() or None,
            "groq": (self.GROQ_API_KEY or "").strip() or None,
            "openrouter": (self.OPENROUTER_API_KEY or "").strip() or None,
            "anthropic": (self.ANTHROPIC_API_KEY or "").strip() or None,
            "custom": (self.OPENAI_API_KEY or "").strip() or None,
        }
        model = (self.AI_MODEL or "").strip() or None
        base_url = (self.OPENAI_BASE_URL or "").strip() or None

        if key_map.get(provider):
            return provider, key_map[provider], model, base_url
        if provider == "custom" and base_url:
            return "custom", key_map.get("custom"), model, base_url

        # Auto-detect if user supplied a different provider's key without changing AI_PROVIDER
        for cand in ("gemini", "openai", "groq", "openrouter", "anthropic"):
            if key_map.get(cand):
                return cand, key_map[cand], model, base_url

        return None, None, model, base_url

    # Uploads
    UPLOAD_DIR: str = os.path.join(_BACKEND_DIR, "uploads")
    MAX_UPLOAD_SIZE_BYTES: int = 10 * 1024 * 1024  # 10 MB

    class Config:
        env_file = _ENV_FILE_PATH
        extra = "allow"


settings = Settings()

# Ensure uploads directory exists
os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
