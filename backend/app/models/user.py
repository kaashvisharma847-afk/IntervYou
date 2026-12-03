import datetime
from sqlalchemy import Column, Integer, String, DateTime, Text, Boolean
from sqlalchemy.orm import relationship
from app.database import Base

class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    firebase_uid = Column(String(128), unique=True, index=True, nullable=True)
    name = Column(String(100), nullable=False)
    email = Column(String(255), unique=True, index=True, nullable=False)
    hashed_password = Column(String(255), nullable=True)
    target_role = Column(String(100), default="Full Stack Developer")
    experience_level = Column(String(50), default="Junior")

    # Per-user AI configuration (encrypted API key, optional override of server .env)
    ai_provider = Column(String(50), nullable=True)
    ai_model = Column(String(120), nullable=True)
    ai_api_key_encrypted = Column(Text, nullable=True)
    ai_base_url = Column(String(500), nullable=True)
    allow_demo_fallback = Column(Boolean, default=False)

    created_at = Column(DateTime, default=datetime.datetime.utcnow)

    # Relationships
    resumes = relationship("Resume", back_populates="user", cascade="all, delete-orphan")
    interviews = relationship("Interview", back_populates="user", cascade="all, delete-orphan")
    quiz_attempts = relationship("QuizAttempt", back_populates="user", cascade="all, delete-orphan")
    progress = relationship("Progress", back_populates="user", uselist=False, cascade="all, delete-orphan")
