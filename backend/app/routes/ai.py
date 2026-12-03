from typing import Optional
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app import models, schemas
from app.dependencies import get_db, get_current_user
from app.services import ai_service
from app.utils.security import encrypt_secret, decrypt_secret

router = APIRouter()


class FollowUpRequest(BaseModel):
    question: str
    user_answer: str
    job_role: Optional[str] = None
    experience_level: Optional[str] = None


class EvaluateFollowUpRequest(BaseModel):
    question: str
    user_answer: str
    job_role: Optional[str] = None
    experience_level: Optional[str] = None
    answer_type: Optional[str] = "typed"


class ImproveAnswerRequest(BaseModel):
    question: str
    user_answer: str
    job_role: Optional[str] = None
    experience_level: Optional[str] = None


class AIConfigUpdateRequest(BaseModel):
    provider: Optional[str] = None
    model: Optional[str] = None
    api_key: Optional[str] = None
    base_url: Optional[str] = None
    allow_demo_fallback: Optional[bool] = None
    clear_api_key: Optional[bool] = False


class AITestRequest(BaseModel):
    provider: Optional[str] = None
    model: Optional[str] = None
    api_key: Optional[str] = None
    base_url: Optional[str] = None


@router.get("/ai/status")
def get_ai_status(current_user: models.User = Depends(get_current_user)):
    return ai_service.get_ai_status_payload(current_user)


@router.put("/ai/config")
def update_ai_config(
    payload: AIConfigUpdateRequest,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    if payload.provider is not None:
        prov = payload.provider.strip().lower()
        if prov and prov not in ai_service.PROVIDER_CATALOG:
            raise HTTPException(status_code=400, detail=f"Unsupported AI provider: {payload.provider}")
        current_user.ai_provider = prov or None

    if payload.model is not None:
        current_user.ai_model = ai_service.normalize_model(
            current_user.ai_provider or "gemini",
            payload.model.strip() or None,
        )

    if payload.base_url is not None:
        current_user.ai_base_url = payload.base_url.strip() or None

    if payload.clear_api_key:
        current_user.ai_api_key_encrypted = None
    elif payload.api_key is not None and payload.api_key.strip():
        current_user.ai_api_key_encrypted = encrypt_secret(payload.api_key.strip())

    if payload.allow_demo_fallback is not None:
        current_user.allow_demo_fallback = bool(payload.allow_demo_fallback)

    db.commit()
    db.refresh(current_user)
    return ai_service.get_ai_status_payload(current_user)


@router.delete("/ai/config")
def clear_ai_config(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    current_user.ai_provider = None
    current_user.ai_model = None
    current_user.ai_api_key_encrypted = None
    current_user.ai_base_url = None
    current_user.allow_demo_fallback = False
    db.commit()
    db.refresh(current_user)
    return ai_service.get_ai_status_payload(current_user)


@router.post("/ai/test")
def test_ai_config(
    payload: AITestRequest,
    current_user: models.User = Depends(get_current_user),
):
    if payload.provider or payload.api_key or payload.base_url:
        prov = (payload.provider or current_user.ai_provider or "gemini").strip().lower()
        if prov not in ai_service.PROVIDER_CATALOG:
            raise HTTPException(status_code=400, detail=f"Unsupported AI provider: {prov}")
        supplied_key = (payload.api_key or "").strip() or decrypt_secret(current_user.ai_api_key_encrypted)
        cfg = ai_service.AIConfig(
            provider=prov,
            api_key=supplied_key,
            model=ai_service.normalize_model(
                prov,
                (payload.model or "").strip() or ai_service.PROVIDER_CATALOG[prov]["default_model"],
            ),
            base_url=(payload.base_url or "").strip() or ai_service.PROVIDER_CATALOG[prov].get("base_url"),
            demo_mode=False,
            source="test",
        )
    else:
        cfg = ai_service.resolve_ai_config(current_user)

    return ai_service.test_ai_connection(cfg)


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

    pdf_bytes = None
    if resume.file_path:
        try:
            with open(resume.file_path, "rb") as f:
                pdf_bytes = f.read()
        except OSError:
            pdf_bytes = None

    cfg = ai_service.resolve_ai_config(current_user)
    analysis = ai_service.analyze_resume(
        resume.extracted_text,
        target_role=current_user.target_role,
        experience_level=current_user.experience_level,
        pdf_bytes=pdf_bytes,
        ai_config=cfg,
    )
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
    cfg = ai_service.resolve_ai_config(current_user)
    follow_up = ai_service.generate_followup_question(
        payload.question,
        payload.user_answer,
        job_role=payload.job_role or current_user.target_role,
        experience_level=payload.experience_level or current_user.experience_level,
        ai_config=cfg,
    )
    return {"follow_up_question": follow_up}


@router.post("/ai/evaluate-followup")
def evaluate_followup(
    payload: EvaluateFollowUpRequest,
    current_user: models.User = Depends(get_current_user),
):
    cfg = ai_service.resolve_ai_config(current_user)
    return ai_service.evaluate_answer(
        question=payload.question,
        expected_concepts=[],
        user_answer=payload.user_answer,
        answer_type=payload.answer_type or "typed",
        job_role=payload.job_role or current_user.target_role,
        experience_level=payload.experience_level or current_user.experience_level,
        ai_config=cfg,
    )


@router.post("/ai/improve-answer")
def improve_answer(
    payload: ImproveAnswerRequest,
    current_user: models.User = Depends(get_current_user),
):
    cfg = ai_service.resolve_ai_config(current_user)
    return ai_service.improve_answer(
        payload.question,
        payload.user_answer,
        job_role=payload.job_role or current_user.target_role,
        experience_level=payload.experience_level or current_user.experience_level,
        ai_config=cfg,
    )
