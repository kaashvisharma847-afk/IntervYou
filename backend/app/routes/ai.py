from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app import models, schemas
from app.dependencies import get_db, get_current_user
from app.services import ai_service

router = APIRouter()


class FollowUpRequest(BaseModel):
    question: str
    user_answer: str


class ImproveAnswerRequest(BaseModel):
    question: str
    user_answer: str


@router.post("/ai/analyze-resume/{resume_id}", response_model=schemas.resume.ResumeResponse)
def reanalyze_resume(
    resume_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    resume = (
        db.query(models.Resume)
        .filter(models.Resume.id == resume_id, models.Resume.user_id == current_user.id)
        .first()
    )
    if not resume:
        raise HTTPException(status_code=404, detail="Resume not found")

    analysis = ai_service.analyze_resume(resume.extracted_text)
    resume.overall_score = int(analysis.get("overall_score", 75))
    resume.skills = analysis.get("skills", [])
    resume.programming_languages = analysis.get("programming_languages", [])
    resume.frameworks = analysis.get("frameworks", [])
    resume.experience_summary = analysis.get("experience_summary", "")
    resume.education = analysis.get("education", "")
    resume.projects = analysis.get("projects", [])
    resume.strengths = analysis.get("strengths", [])
    resume.weaknesses = analysis.get("weaknesses", [])
    resume.missing_skills = analysis.get("missing_skills", [])
    resume.suggestions = analysis.get("suggestions", [])
    resume.recommended_topics = analysis.get("recommended_topics", [])
    db.commit()
    db.refresh(resume)
    return resume


@router.post("/ai/follow-up")
def generate_followup(
    payload: FollowUpRequest,
    current_user: models.User = Depends(get_current_user),
):
    return {"follow_up_question": ai_service.generate_followup_question(payload.question, payload.user_answer)}


@router.post("/ai/improve-answer")
def improve_answer(
    payload: ImproveAnswerRequest,
    current_user: models.User = Depends(get_current_user),
):
    return ai_service.improve_answer(payload.question, payload.user_answer)
