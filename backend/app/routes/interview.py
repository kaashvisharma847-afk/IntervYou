import datetime
from typing import List
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session, joinedload

from app import models, schemas
from app.dependencies import get_db, get_current_user
from app.services import ai_service

router = APIRouter()


def _update_user_progress(db: Session, user_id: int):
    """Recalculate and persist Progress metrics for a user."""
    completed = (
        db.query(models.Interview)
        .filter(models.Interview.user_id == user_id, models.Interview.status == "completed")
        .all()
    )
    progress = db.query(models.Progress).filter(models.Progress.user_id == user_id).first()
    if not progress:
        progress = models.Progress(user_id=user_id)
        db.add(progress)

    if completed:
        n = len(completed)
        progress.total_interviews = n
        progress.avg_overall_score = round(sum(i.overall_score for i in completed) / n, 1)
        tech_list = [i for i in completed if i.interview_type in ("technical", "mixed", "resume_based")]
        hr_list = [i for i in completed if i.interview_type == "hr"]
        progress.avg_tech_score = round(
            sum(i.technical_score for i in tech_list) / len(tech_list), 1
        ) if tech_list else progress.avg_overall_score
        progress.avg_hr_score = round(
            sum(i.overall_score for i in hr_list) / len(hr_list), 1
        ) if hr_list else round(sum(i.communication_score for i in completed) / n, 1)
        progress.avg_comm_score = round(sum(i.communication_score for i in completed) / n, 1)
        progress.best_score = round(max(i.overall_score for i in completed), 1)

    total_answers = db.query(models.Answer).filter(models.Answer.user_id == user_id).count()
    progress.total_questions_answered = total_answers

    # Update skill breakdown from answered questions
    answers = (
        db.query(models.Answer)
        .options(joinedload(models.Answer.question), joinedload(models.Answer.evaluation))
        .filter(models.Answer.user_id == user_id)
        .all()
    )
    cat_scores = {}
    for ans in answers:
        if ans.question and ans.evaluation:
            cat = ans.question.category
            cat_scores.setdefault(cat, []).append(ans.evaluation.score * 10)
    progress.skill_breakdown = {
        cat: round(sum(vals) / len(vals), 1) for cat, vals in cat_scores.items()
    }
    db.commit()


@router.post("/interview/start", response_model=schemas.interview.InterviewResponse)
def start_interview(
    payload: schemas.interview.InterviewCreate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    resume_text = None
    selected_resume_id = payload.resume_id
    if selected_resume_id:
        resume = (
            db.query(models.Resume)
            .filter(models.Resume.id == selected_resume_id, models.Resume.user_id == current_user.id)
            .first()
        )
        if not resume:
            raise HTTPException(status_code=404, detail="Selected resume not found")
        resume_text = resume.extracted_text
    elif payload.interview_type == "resume_based":
        latest_resume = (
            db.query(models.Resume)
            .filter(models.Resume.user_id == current_user.id)
            .order_by(models.Resume.created_at.desc())
            .first()
        )
        if not latest_resume:
            raise HTTPException(
                status_code=400,
                detail="Please upload a resume in Resume Analyzer before starting a resume-based interview.",
            )
        selected_resume_id = latest_resume.id
        resume_text = latest_resume.extracted_text

    cfg = ai_service.resolve_ai_config(current_user)
    q_count = max(1, min(payload.question_count or 5, 10))
    generated_questions = ai_service.generate_interview_questions(
        interview_type=payload.interview_type,
        job_role=payload.job_role,
        experience_level=payload.experience_level,
        question_count=q_count,
        resume_text=resume_text,
        ai_config=cfg,
    )

    interview = models.Interview(
        user_id=current_user.id,
        resume_id=selected_resume_id,
        interview_type=payload.interview_type,
        job_role=payload.job_role,
        experience_level=payload.experience_level,
        status="in_progress",
        total_questions=len(generated_questions),
    )
    db.add(interview)
    db.flush()

    for idx, q in enumerate(generated_questions):
        question_obj = models.InterviewQuestion(
            interview_id=interview.id,
            order_index=idx,
            question=q["question"],
            category=q.get("category", "General"),
            difficulty=q.get("difficulty", "Medium"),
            expected_concepts=q.get("expected_concepts", []),
        )
        db.add(question_obj)

    db.commit()
    db.refresh(interview)
    return interview


@router.get("/interview", response_model=List[schemas.interview.InterviewResponse])
def list_interviews(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    interviews = (
        db.query(models.Interview)
        .options(
            joinedload(models.Interview.questions),
            joinedload(models.Interview.answers).joinedload(models.Answer.evaluation),
        )
        .filter(models.Interview.user_id == current_user.id)
        .order_by(models.Interview.created_at.desc())
        .all()
    )
    return interviews


@router.get("/interview/{interview_id}", response_model=schemas.interview.InterviewResponse)
def get_interview(
    interview_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    interview = (
        db.query(models.Interview)
        .options(
            joinedload(models.Interview.questions),
            joinedload(models.Interview.answers).joinedload(models.Answer.evaluation),
        )
        .filter(models.Interview.id == interview_id, models.Interview.user_id == current_user.id)
        .first()
    )
    if not interview:
        raise HTTPException(status_code=404, detail="Interview not found")
    return interview


@router.post("/interview/{interview_id}/answer", response_model=schemas.interview.AnswerResponse)
def submit_answer(
    interview_id: int,
    payload: schemas.interview.AnswerSubmit,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    interview = (
        db.query(models.Interview)
        .filter(models.Interview.id == interview_id, models.Interview.user_id == current_user.id)
        .first()
    )
    if not interview:
        raise HTTPException(status_code=404, detail="Interview not found")

    question = (
        db.query(models.InterviewQuestion)
        .filter(
            models.InterviewQuestion.id == payload.question_id,
            models.InterviewQuestion.interview_id == interview_id,
        )
        .first()
    )
    if not question:
        raise HTTPException(status_code=404, detail="Question not found in this interview")

    # Replace existing answer if user re-submits for the same question
    existing_ans = (
        db.query(models.Answer)
        .filter(models.Answer.interview_id == interview_id, models.Answer.question_id == payload.question_id)
        .first()
    )
    if existing_ans:
        db.delete(existing_ans)
        db.flush()

    answer = models.Answer(
        interview_id=interview_id,
        question_id=payload.question_id,
        user_id=current_user.id,
        user_answer=payload.user_answer,
        answer_type=payload.answer_type or "typed",
        audio_duration_seconds=payload.audio_duration_seconds or 0.0,
    )
    db.add(answer)
    db.flush()

    cfg = ai_service.resolve_ai_config(current_user)
    eval_data = ai_service.evaluate_answer(
        question=question.question,
        expected_concepts=question.expected_concepts or [],
        user_answer=payload.user_answer,
        answer_type=payload.answer_type or "typed",
        audio_duration_seconds=payload.audio_duration_seconds or 0.0,
        job_role=interview.job_role,
        experience_level=interview.experience_level,
        interview_type=interview.interview_type,
        ai_config=cfg,
    )
    evaluation = models.Evaluation(
        answer_id=answer.id,
        score=eval_data["score"],
        correctness=eval_data["correctness"],
        technical_depth=eval_data["technical_depth"],
        clarity=eval_data["clarity"],
        confidence=eval_data["confidence"],
        professionalism=eval_data["professionalism"],
        grammar_score=eval_data["grammar_score"],
        strengths=eval_data["strengths"],
        weaknesses=eval_data["weaknesses"],
        missing_points=eval_data["missing_points"],
        filler_words=eval_data["filler_words"],
        ideal_answer=eval_data["ideal_answer"],
        improvement_tip=eval_data["improvement_tip"],
    )
    db.add(evaluation)

    if payload.audio_duration_seconds:
        interview.duration_seconds += int(payload.audio_duration_seconds)

    db.commit()
    db.refresh(answer)
    return answer


@router.post("/interview/{interview_id}/complete", response_model=schemas.interview.InterviewResponse)
def complete_interview(
    interview_id: int,
    duration_seconds: int = 0,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    interview = (
        db.query(models.Interview)
        .options(
            joinedload(models.Interview.questions),
            joinedload(models.Interview.answers).joinedload(models.Answer.evaluation),
        )
        .filter(models.Interview.id == interview_id, models.Interview.user_id == current_user.id)
        .first()
    )
    if not interview:
        raise HTTPException(status_code=404, detail="Interview not found")

    q_map = {q.id: q.question for q in interview.questions}
    q_and_e = [
        {"question": q_map.get(ans.question_id, ""), "user_answer": ans.user_answer, "eval": ans.evaluation}
        for ans in interview.answers
        if ans.evaluation is not None
    ]

    cfg = ai_service.resolve_ai_config(current_user)
    report = ai_service.generate_final_report(
        job_role=interview.job_role,
        interview_type=interview.interview_type,
        questions_and_evals=q_and_e,
        experience_level=interview.experience_level,
        ai_config=cfg,
    )

    interview.status = "completed"
    interview.completed_at = datetime.datetime.utcnow()
    if duration_seconds > 0:
        interview.duration_seconds = duration_seconds
    elif interview.duration_seconds == 0:
        interview.duration_seconds = max(60, len(interview.answers) * 75)

    interview.overall_score = report["overall_score"]
    interview.technical_score = report["technical_knowledge"]
    interview.communication_score = report["communication"]
    interview.problem_solving_score = report["problem_solving"]
    interview.confidence_score = report["confidence"]
    interview.final_report = report

    db.commit()
    _update_user_progress(db, current_user.id)
    db.refresh(interview)
    return interview


@router.delete("/interview/{interview_id}")
def delete_interview(
    interview_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    interview = (
        db.query(models.Interview)
        .filter(models.Interview.id == interview_id, models.Interview.user_id == current_user.id)
        .first()
    )
    if not interview:
        raise HTTPException(status_code=404, detail="Interview not found")
    db.delete(interview)
    db.commit()
    _update_user_progress(db, current_user.id)
    return {"message": "Interview deleted"}
