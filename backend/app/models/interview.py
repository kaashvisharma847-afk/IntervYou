import datetime
from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey, JSON, Boolean, Float
from sqlalchemy.orm import relationship
from app.database import Base

class Interview(Base):
    __tablename__ = "interviews"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    resume_id = Column(Integer, ForeignKey("resumes.id", ondelete="SET NULL"), nullable=True)
    
    interview_type = Column(String(50), nullable=False)  # technical, hr, voice, mixed, resume_based
    job_role = Column(String(100), nullable=False)
    experience_level = Column(String(50), nullable=False)
    status = Column(String(50), default="in_progress")  # in_progress, completed, abandoned
    
    total_questions = Column(Integer, default=5)
    duration_seconds = Column(Integer, default=0)
    
    # Aggregated Scores (0-100 or 0-10 scaled to 100)
    overall_score = Column(Float, default=0.0)
    technical_score = Column(Float, default=0.0)
    communication_score = Column(Float, default=0.0)
    problem_solving_score = Column(Float, default=0.0)
    confidence_score = Column(Float, default=0.0)
    
    # Full AI Report JSON
    final_report = Column(JSON, nullable=True)
    
    created_at = Column(DateTime, default=datetime.datetime.utcnow)
    completed_at = Column(DateTime, nullable=True)

    # Relationships
    user = relationship("User", back_populates="interviews")
    resume = relationship("Resume", back_populates="interviews")
    questions = relationship("InterviewQuestion", back_populates="interview", cascade="all, delete-orphan", order_by="InterviewQuestion.order_index")
    answers = relationship("Answer", back_populates="interview", cascade="all, delete-orphan")


class InterviewQuestion(Base):
    __tablename__ = "interview_questions"

    id = Column(Integer, primary_key=True, index=True)
    interview_id = Column(Integer, ForeignKey("interviews.id", ondelete="CASCADE"), nullable=False)
    order_index = Column(Integer, nullable=False, default=0)
    
    question = Column(Text, nullable=False)
    category = Column(String(100), nullable=False)
    difficulty = Column(String(50), default="Medium")
    expected_concepts = Column(JSON, default=list)

    # Relationships
    interview = relationship("Interview", back_populates="questions")
    answers = relationship("Answer", back_populates="question", cascade="all, delete-orphan")


class Answer(Base):
    __tablename__ = "answers"

    id = Column(Integer, primary_key=True, index=True)
    interview_id = Column(Integer, ForeignKey("interviews.id", ondelete="CASCADE"), nullable=False)
    question_id = Column(Integer, ForeignKey("interview_questions.id", ondelete="CASCADE"), nullable=False)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    
    user_answer = Column(Text, nullable=False)
    answer_type = Column(String(20), default="typed")  # typed, voice
    audio_duration_seconds = Column(Float, default=0.0)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)

    # Relationships
    interview = relationship("Interview", back_populates="answers")
    question = relationship("InterviewQuestion", back_populates="answers")
    evaluation = relationship("Evaluation", back_populates="answer", uselist=False, cascade="all, delete-orphan")


class Evaluation(Base):
    __tablename__ = "evaluations"

    id = Column(Integer, primary_key=True, index=True)
    answer_id = Column(Integer, ForeignKey("answers.id", ondelete="CASCADE"), nullable=False, unique=True)
    
    score = Column(Float, default=0.0)  # 0 to 10 scale
    correctness = Column(Float, default=0.0)
    technical_depth = Column(Float, default=0.0)
    clarity = Column(Float, default=0.0)
    confidence = Column(Float, default=0.0)
    professionalism = Column(Float, default=0.0)
    grammar_score = Column(Float, default=0.0)
    
    strengths = Column(JSON, default=list)
    weaknesses = Column(JSON, default=list)
    missing_points = Column(JSON, default=list)
    filler_words = Column(JSON, default=list)
    
    ideal_answer = Column(Text, default="")
    improvement_tip = Column(Text, default="")
    created_at = Column(DateTime, default=datetime.datetime.utcnow)

    # Relationship
    answer = relationship("Answer", back_populates="evaluation")
