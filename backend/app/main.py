import logging
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from app.routes import auth, resume, interview, ai, speech, quiz, dashboard
from app.config import settings, _DEV_DEFAULT_SECRET
from app.database import Base, engine, SessionLocal
from app.routes.quiz import seed_quizzes

logger = logging.getLogger(__name__)

app = FastAPI(
    title=settings.PROJECT_NAME,
    version="1.0.0",
    docs_url=None if settings.is_production else "/docs",
    redoc_url=None if settings.is_production else "/redoc",
)

# CORS configuration (explicit origins only; never wildcard with allow_credentials=True)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.get_cors_origins(),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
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


@app.on_event("startup")
async def startup_event():
    if settings.is_production and settings.SECRET_KEY == _DEV_DEFAULT_SECRET:
        logger.warning("SECRET_KEY is using the default development value in production! Set SECRET_KEY env var.")
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        # Ensure firebase_uid column exists on existing SQLite users table
        if settings.DATABASE_URL.startswith("sqlite"):
            cols = [row[1] for row in db.execute(text("PRAGMA table_info(users)")).fetchall()]
            if "firebase_uid" not in cols:
                db.execute(text("ALTER TABLE users ADD COLUMN firebase_uid VARCHAR(128)"))
                db.execute(text("CREATE UNIQUE INDEX IF NOT EXISTS ix_users_firebase_uid ON users(firebase_uid)"))
                db.commit()
        seed_quizzes(db)
    finally:
        db.close()


@app.get("/health")
async def health_check():
    return {
        "status": "ok",
        "project": settings.PROJECT_NAME,
        "demo_mode": settings.DEMO_MODE,
    }
