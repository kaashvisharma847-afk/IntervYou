import logging
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from app.routes import auth, resume, interview, ai, speech, quiz, dashboard
from app.config import settings, _DEV_DEFAULT_SECRET
from app.database import Base, engine, SessionLocal
from app.routes.quiz import seed_quizzes
from app.services.ai_service import AIProviderError, resolve_ai_config

logger = logging.getLogger(__name__)

app = FastAPI(
    title=settings.PROJECT_NAME,
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

# CORS configuration (explicit origins only; never wildcard with allow_credentials=True)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.get_cors_origins(),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(AIProviderError)
async def ai_provider_exception_handler(request: Request, exc: AIProviderError):
    logger.warning("AI provider error on %s %s (%s): %s", request.method, request.url.path, exc.provider, exc.message)
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.message, "provider": exc.provider},
    )


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.exception("Unhandled exception on %s %s", request.method, request.url.path)
    detail = "Internal server error" if settings.is_production else str(exc)
    return JSONResponse(status_code=500, content={"detail": detail})


# Include routers with prefix /api
app.include_router(auth.router, prefix=settings.API_V1_STR, tags=["Authentication"])
app.include_router(resume.router, prefix=settings.API_V1_STR, tags=["Resume"])
app.include_router(interview.router, prefix=settings.API_V1_STR, tags=["Interview"])
app.include_router(ai.router, prefix=settings.API_V1_STR, tags=["AI Assistant"])
app.include_router(speech.router, prefix=settings.API_V1_STR, tags=["Speech"])
app.include_router(quiz.router, prefix=settings.API_V1_STR, tags=["Quiz"])
app.include_router(dashboard.router, prefix=settings.API_V1_STR, tags=["Dashboard"])


def _ensure_column_migrations(db) -> None:
    """Safely add new columns to existing SQLite or PostgreSQL tables without data loss."""
    migrations = {
        "users": [
            ("firebase_uid", "VARCHAR(128)", "CREATE UNIQUE INDEX IF NOT EXISTS ix_users_firebase_uid ON users(firebase_uid)"),
            ("ai_provider", "VARCHAR(50)", None),
            ("ai_model", "VARCHAR(120)", None),
            ("ai_api_key_encrypted", "TEXT", None),
            ("ai_base_url", "VARCHAR(500)", None),
            ("allow_demo_fallback", "BOOLEAN DEFAULT FALSE", None),
        ],
        "quizzes": [
            ("user_id", "INTEGER", None),
            ("difficulty", "VARCHAR(50) DEFAULT 'Mixed'", None),
            ("is_ai_generated", "BOOLEAN DEFAULT FALSE", None),
        ],
    }

    is_sqlite = settings.DATABASE_URL.startswith("sqlite")
    for table, columns in migrations.items():
        if is_sqlite:
            existing_cols = {row[1] for row in db.execute(text(f"PRAGMA table_info({table})")).fetchall()}
            for col_name, col_type, post_sql in columns:
                if col_name not in existing_cols:
                    db.execute(text(f"ALTER TABLE {table} ADD COLUMN {col_name} {col_type}"))
                    if post_sql:
                        db.execute(text(post_sql))
        else:
            for col_name, col_type, post_sql in columns:
                db.execute(text(f"ALTER TABLE {table} ADD COLUMN IF NOT EXISTS {col_name} {col_type}"))
                if post_sql:
                    db.execute(text(post_sql))
    db.commit()


@app.on_event("startup")
async def startup_event():
    if settings.is_production and settings.SECRET_KEY == _DEV_DEFAULT_SECRET:
        logger.warning("SECRET_KEY is using the default development value in production! Set SECRET_KEY env var.")
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        _ensure_column_migrations(db)
        seed_quizzes(db)
    finally:
        db.close()


@app.get("/health")
async def health_check():
    cfg = resolve_ai_config()
    return {
        "status": "ok",
        "project": settings.PROJECT_NAME,
        "demo_mode": cfg.demo_mode,
        "ai_configured": cfg.is_live,
        "ai_provider": cfg.provider,
        "ai_model": cfg.effective_model,
    }
