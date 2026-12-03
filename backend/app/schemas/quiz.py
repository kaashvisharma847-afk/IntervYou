from pydantic import BaseModel
from typing import List, Dict, Optional, Any
from datetime import datetime

class QuizQuestionResponse(BaseModel):
    id: int
    question: str
    options: List[str]
    difficulty: str

    class Config:
        from_attributes = True

class QuizQuestionWithAnswerResponse(QuizQuestionResponse):
    correct_answer: int
    explanation: str

class QuizListItem(BaseModel):
    id: int
    title: str
    category: str
    description: str
    difficulty: Optional[str] = "Mixed"
    is_ai_generated: Optional[bool] = False
    time_limit_seconds: int
    total_questions: int

    class Config:
        from_attributes = True

class QuizDetail(QuizListItem):
    questions: List[QuizQuestionResponse]

class QuizGenerateRequest(BaseModel):
    topic: str
    category: Optional[str] = "Custom"
    difficulty: Optional[str] = "Mixed"
    question_count: Optional[int] = 5
    use_resume_context: Optional[bool] = False

class QuizSubmit(BaseModel):
    answers: Dict[int, int]  # question_id -> chosen option index

class QuizAttemptResponse(BaseModel):
    id: int
    quiz_id: int
    quiz_title: Optional[str] = None
    score: float
    total_questions: int
    correct_count: int
    wrong_count: int
    percentage: float
    user_answers: Dict[str, Any]
    category_breakdown: Dict[str, Any]
    created_at: datetime

    class Config:
        from_attributes = True
