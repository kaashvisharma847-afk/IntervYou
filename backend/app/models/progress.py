import datetime
from sqlalchemy import Column, Integer, Float, DateTime, ForeignKey, JSON
from sqlalchemy.orm import relationship
from app.database import Base

class Progress(Base):
    __tablename__ = "progress"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, unique=True)
    
    total_interviews = Column(Integer, default=0)
    total_questions_answered = Column(Integer, default=0)
    avg_overall_score = Column(Float, default=0.0)
    avg_tech_score = Column(Float, default=0.0)
    avg_hr_score = Column(Float, default=0.0)
    avg_comm_score = Column(Float, default=0.0)
    avg_quiz_score = Column(Float, default=0.0)
    best_score = Column(Float, default=0.0)
    
    skill_breakdown = Column(JSON, default=dict)  # {"React": 78, "SQL": 65, "DSA": 70, etc.}
    updated_at = Column(DateTime, default=datetime.datetime.utcnow, onupdate=datetime.datetime.utcnow)

    # Relationship
    user = relationship("User", back_populates="progress")
