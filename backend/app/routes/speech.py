import re
from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app import models
from app.dependencies import get_current_user
from app.services.ai_service import FILLER_WORDS

router = APIRouter()


class SpeechAnalyzeRequest(BaseModel):
    transcript: str
    duration_seconds: float = 30.0


@router.post("/speech/analyze")
def analyze_speech(
    payload: SpeechAnalyzeRequest,
    current_user: models.User = Depends(get_current_user),
):
    text = payload.transcript.strip()
    words = re.findall(r"\b\w+\b", text.lower())
    word_count = len(words)
    duration_min = max(payload.duration_seconds / 60.0, 0.1)
    wpm = round(word_count / duration_min)

    filler_counts = {}
    for fw in FILLER_WORDS:
        matches = len(re.findall(rf"\b{re.escape(fw)}\b", text.lower()))
        if matches > 0:
            filler_counts[fw] = matches

    total_fillers = sum(filler_counts.values())
    if wpm < 95:
        pacing = "A bit slow — try to maintain a conversational 120–150 WPM."
    elif wpm <= 165:
        pacing = "Optimal speaking pace (120–160 WPM) — clear and engaging."
    else:
        pacing = "Slightly fast — pause briefly between key points for emphasis."

    clarity_score = round(max(4.0, min(10.0, 9.2 - total_fillers * 0.45)), 1)
    confidence_score = round(max(4.0, min(10.0, 9.0 - total_fillers * 0.5 - (1.0 if word_count < 15 else 0))), 1)

    return {
        "word_count": word_count,
        "wpm": wpm,
        "filler_words": filler_counts,
        "total_fillers": total_fillers,
        "pacing_feedback": pacing,
        "clarity_score": clarity_score,
        "confidence_score": confidence_score,
    }
