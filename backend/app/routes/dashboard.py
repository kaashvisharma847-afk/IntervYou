from typing import Dict, Any
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session, joinedload

from app import models, schemas
from app.dependencies import get_db, get_current_user

router = APIRouter()


@router.get("/dashboard/stats", response_model=schemas.dashboard.DashboardStats)
def get_dashboard_stats(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    interviews = (
        db.query(models.Interview)
        .filter(models.Interview.user_id == current_user.id)
        .order_by(models.Interview.created_at.desc())
        .all()
    )
    completed = [i for i in interviews if i.status == "completed"]

    answers = (
        db.query(models.Answer)
        .options(joinedload(models.Answer.question), joinedload(models.Answer.evaluation))
        .filter(models.Answer.user_id == current_user.id)
        .all()
    )
    quiz_attempts = (
        db.query(models.QuizAttempt)
        .filter(models.QuizAttempt.user_id == current_user.id)
        .all()
    )

    n = len(completed)
    overall_score = round(sum(i.overall_score for i in completed) / n, 1) if n else 0.0
    tech_list = [i for i in completed if i.interview_type in ("technical", "mixed", "resume_based")]
    hr_list = [i for i in completed if i.interview_type == "hr"]
    technical_score = round(sum(i.technical_score for i in tech_list) / len(tech_list), 1) if tech_list else overall_score
    hr_score = round(sum(i.overall_score for i in hr_list) / len(hr_list), 1) if hr_list else (
        round(sum(i.communication_score for i in completed) / n, 1) if n else 0.0
    )
    communication_score = round(sum(i.communication_score for i in completed) / n, 1) if n else 0.0
    quiz_score = round(sum(a.percentage for a in quiz_attempts) / len(quiz_attempts), 1) if quiz_attempts else 0.0
    best_score = round(max(i.overall_score for i in completed), 1) if n else 0.0

    performance_over_time = [
        {
            "name": f"#{idx + 1}",
            "date": i.created_at.strftime("%b %d"),
            "score": round(i.overall_score, 1),
            "type": i.interview_type,
        }
        for idx, i in enumerate(reversed(completed[:10]))
    ]

    cat_map: Dict[str, list] = {}
    evals = []
    for ans in answers:
        if ans.evaluation:
            evals.append(ans.evaluation)
            if ans.question:
                cat_map.setdefault(ans.question.category, []).append(ans.evaluation.score * 10)

    category_performance = [
        {"category": cat, "score": round(sum(vals) / len(vals), 1), "count": len(vals)}
        for cat, vals in cat_map.items()
    ]

    areas_to_improve = sorted(
        [c for c in category_performance if c["score"] < 75],
        key=lambda x: x["score"],
    )[:4]

    if evals:
        en = len(evals)
        comm_metrics = {
            "clarity": round(sum(e.clarity for e in evals) / en * 10, 1),
            "confidence": round(sum(e.confidence for e in evals) / en * 10, 1),
            "professionalism": round(sum(e.professionalism for e in evals) / en * 10, 1),
            "grammar": round(sum(e.grammar_score for e in evals) / en * 10, 1),
        }
    else:
        comm_metrics = {"clarity": 0.0, "confidence": 0.0, "professionalism": 0.0, "grammar": 0.0}

    return schemas.dashboard.DashboardStats(
        overall_interview_score=overall_score,
        technical_score=technical_score,
        hr_score=hr_score,
        communication_score=communication_score,
        quiz_score=quiz_score,
        number_of_interviews=len(interviews),
        number_of_questions_answered=len(answers),
        average_score=overall_score,
        best_score=best_score,
        recent_interviews=interviews[:5],
        performance_over_time=performance_over_time,
        category_performance=category_performance,
        areas_to_improve=areas_to_improve,
        communication_metrics=comm_metrics,
    )


@router.get("/dashboard/progress")
def get_progress_details(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
) -> Dict[str, Any]:
    progress = db.query(models.Progress).filter(models.Progress.user_id == current_user.id).first()
    resumes_count = db.query(models.Resume).filter(models.Resume.user_id == current_user.id).count()
    quiz_attempts = (
        db.query(models.QuizAttempt)
        .options(joinedload(models.QuizAttempt.quiz))
        .filter(models.QuizAttempt.user_id == current_user.id)
        .order_by(models.QuizAttempt.created_at.desc())
        .all()
    )
    return {
        "total_interviews": progress.total_interviews if progress else 0,
        "total_questions_answered": progress.total_questions_answered if progress else 0,
        "avg_overall_score": progress.avg_overall_score if progress else 0.0,
        "avg_tech_score": progress.avg_tech_score if progress else 0.0,
        "avg_hr_score": progress.avg_hr_score if progress else 0.0,
        "avg_comm_score": progress.avg_comm_score if progress else 0.0,
        "avg_quiz_score": progress.avg_quiz_score if progress else 0.0,
        "best_score": progress.best_score if progress else 0.0,
        "skill_breakdown": progress.skill_breakdown if progress else {},
        "resumes_count": resumes_count,
        "quiz_attempts_count": len(quiz_attempts),
        "recent_quiz_attempts": [
            {
                "id": a.id,
                "quiz_title": a.quiz.title if a.quiz else "Quiz",
                "percentage": a.percentage,
                "correct_count": a.correct_count,
                "total_questions": a.total_questions,
                "created_at": a.created_at,
            }
            for a in quiz_attempts[:10]
        ],
    }
