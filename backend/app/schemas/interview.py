from pydantic import BaseModel
from typing import List, Optional, Dict, Any
from datetime import datetime

class InterviewCreate(BaseModel):
    interview_type: str  # technical, hr, voice, mixed, resume_based
    job_role: str
    experience_level: str
    resume_id: Optional[int] = None
    question_count: Optional[int] = 5

class QuestionResponse(BaseModel):
    id: int
    order_index: int
    question: str
    category: str
    difficulty: str
    expected_concepts: List[str]

    class Config:
        from_attributes = True

class AnswerSubmit(BaseModel):
    question_id: int
    user_answer: str
    answer_type: Optional[str] = "typed"  # typed, voice
    audio_duration_seconds: Optional[float] = 0.0

class EvaluationResponse(BaseModel):
    id: int
    answer_id: int
    score: float
    correctness: float
    technical_depth: float
    clarity: float
    confidence: float
    professionalism: float
    grammar_score: float
    strengths: List[str]
    weaknesses: List[str]
    missing_points: List[str]
    filler_words: List[str]
    ideal_answer: str
    improvement_tip: str
    created_at: datetime

    class Config:
        from_attributes = True

class AnswerResponse(BaseModel):
    id: int
    question_id: int
    user_answer: str
    answer_type: str
    audio_duration_seconds: float
    evaluation: Optional[EvaluationResponse] = None
    created_at: datetime

    class Config:
        from_attributes = True

class FinalReport(BaseModel):
    overall_score: float
    technical_knowledge: float
    communication: float
    problem_solving: float
    confidence: float
    answer_quality: float
    strengths: List[str]
    weaknesses: List[str]
    questions_answered_well: List[str]
    questions_answered_poorly: List[str]
    recommended_topics: List[str]
    personalized_improvement_plan: List[str]
    ai_final_feedback: str

class InterviewResponse(BaseModel):
    id: int
    user_id: int
    resume_id: Optional[int] = None
    interview_type: str
    job_role: str
    experience_level: str
    status: str
    total_questions: int
    duration_seconds: int
    overall_score: float
    technical_score: float
    communication_score: float
    problem_solving_score: float
    confidence_score: float
    final_report: Optional[Dict[str, Any]] = None
    created_at: datetime
    completed_at: Optional[datetime] = None
    questions: List[QuestionResponse] = []
    answers: List[AnswerResponse] = []

    class Config:
        from_attributes = True
