import datetime
import os
import uuid
from typing import List
from fastapi import APIRouter, Depends, UploadFile, File, HTTPException
from sqlalchemy.orm import Session
from pypdf import PdfReader

from app import models, schemas
from app.config import settings
from app.dependencies import get_db, get_current_user
from app.services import ai_service

router = APIRouter()


def extract_text_from_pdf(file_path: str) -> str:
    try:
        reader = PdfReader(file_path)
        text = "\n".join(page.extract_text() or "" for page in reader.pages)
        return text.strip()
    except Exception:
        raise HTTPException(status_code=500, detail="Failed to extract text from the uploaded PDF.")


@router.post("/resume/upload", response_model=schemas.resume.ResumeResponse)
def upload_resume(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    filename = os.path.basename(file.filename or "resume.pdf")
    if file.content_type != "application/pdf" and not filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are allowed")

    contents = file.file.read()
    if len(contents) > settings.MAX_UPLOAD_SIZE_BYTES:
        raise HTTPException(status_code=413, detail="File too large (max 10 MB)")

    os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
    safe_name = f"{current_user.id}_{uuid.uuid4().hex[:8]}_{filename}"
    file_path = os.path.join(settings.UPLOAD_DIR, safe_name)
    with open(file_path, "wb") as f:
        f.write(contents)

    extracted_text = extract_text_from_pdf(file_path)
    cfg = ai_service.resolve_ai_config(current_user)
    try:
        analysis = ai_service.analyze_resume(
            extracted_text,
            target_role=current_user.target_role,
            experience_level=current_user.experience_level,
            pdf_bytes=contents,
            ai_config=cfg,
        )
    except Exception:
        if os.path.exists(file_path):
            try:
                os.remove(file_path)
            except OSError:
                pass
        raise

    if not extracted_text:
        extracted_text = (
            f"Resume summary for {filename}: "
            + (analysis.get("experience_summary") or "")
            + "\nSkills: "
            + ", ".join(analysis.get("skills", []))
            + "\nProjects: "
            + "; ".join(analysis.get("projects", []))
        ).strip()

    resume = models.Resume(
        user_id=current_user.id,
        filename=filename,
        file_path=file_path,
        extracted_text=extracted_text,
        overall_score=int(analysis.get("overall_score", 70)),
        skills=analysis.get("skills", []),
        programming_languages=analysis.get("programming_languages", []),
        frameworks=analysis.get("frameworks", []),
        experience_summary=analysis.get("experience_summary", ""),
        education=analysis.get("education", ""),
        projects=analysis.get("projects", []),
        strengths=analysis.get("strengths", []),
        weaknesses=analysis.get("weaknesses", []),
        missing_skills=analysis.get("missing_skills", []),
        suggestions=analysis.get("suggestions", []),
        recommended_topics=analysis.get("recommended_topics", []),
    )
    db.add(resume)
    db.commit()
    db.refresh(resume)
    return resume


@router.get("/resume", response_model=List[schemas.resume.ResumeListItem])
def list_resumes(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    resumes = (
        db.query(models.Resume)
        .filter(models.Resume.user_id == current_user.id)
        .order_by(models.Resume.created_at.desc())
        .all()
    )
    return resumes


@router.get("/resume/{resume_id}", response_model=schemas.resume.ResumeResponse)
def get_resume(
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
    return resume


@router.get("/resume/{resume_id}/analysis", response_model=schemas.resume.ResumeAnalysis)
def get_resume_analysis(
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

    return schemas.resume.ResumeAnalysis(
        overall_score=resume.overall_score,
        skills=resume.skills or [],
        programming_languages=resume.programming_languages or [],
        frameworks=resume.frameworks or [],
        experience_summary=resume.experience_summary or "",
        education=resume.education or "",
        projects=resume.projects or [],
        strengths=resume.strengths or [],
        weaknesses=resume.weaknesses or [],
        missing_skills=resume.missing_skills or [],
        suggestions=resume.suggestions or [],
        recommended_topics=resume.recommended_topics or [],
    )


@router.delete("/resume/{resume_id}")
def delete_resume(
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
    if resume.file_path and os.path.exists(resume.file_path):
        try:
            os.remove(resume.file_path)
        except OSError:
            pass
    db.delete(resume)
    db.commit()
    return {"message": "Resume deleted"}
