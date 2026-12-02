from pydantic import BaseModel
from typing import List, Optional
from datetime import datetime

class ResumeAnalysis(BaseModel):
    overall_score: int
    skills: List[str]
    programming_languages: List[str]
    frameworks: List[str]
    experience_summary: str
    education: str
    projects: List[str]
    strengths: List[str]
    weaknesses: List[str]
    missing_skills: List[str]
    suggestions: List[str]
    recommended_topics: List[str]

class ResumeResponse(BaseModel):
    id: int
    user_id: int
    filename: str
    overall_score: int
    skills: List[str]
    programming_languages: List[str]
    frameworks: List[str]
    experience_summary: str
    education: str
    projects: List[str]
    strengths: List[str]
    weaknesses: List[str]
    missing_skills: List[str]
    suggestions: List[str]
    recommended_topics: List[str]
    created_at: datetime

    class Config:
        from_attributes = True

class ResumeListItem(BaseModel):
    id: int
    filename: str
    overall_score: int
    created_at: datetime

    class Config:
        from_attributes = True
