from pydantic import BaseModel
from typing import List, Dict, Any, Optional
from datetime import datetime

class RecentInterviewItem(BaseModel):
    id: int
    interview_type: str
    job_role: str
    overall_score: float
    status: str
    total_questions: int
    duration_seconds: int
    created_at: datetime

    class Config:
        from_attributes = True

class DashboardStats(BaseModel):
    overall_interview_score: float
    technical_score: float
    hr_score: float
    communication_score: float
    quiz_score: float
    number_of_interviews: int
    number_of_questions_answered: int
    average_score: float
    best_score: float
    recent_interviews: List[RecentInterviewItem]
    performance_over_time: List[Dict[str, Any]]
    category_performance: List[Dict[str, Any]]
    areas_to_improve: List[Dict[str, Any]]
    communication_metrics: Dict[str, float]
