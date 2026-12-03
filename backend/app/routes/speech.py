from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from pydantic import BaseModel

from app import models
from app.dependencies import get_current_user
from app.services import ai_service

router = APIRouter()

MAX_AUDIO_BYTES = 25 * 1024 * 1024  # 25 MB


class SpeechAnalyzeRequest(BaseModel):
    transcript: str
    duration_seconds: float = 30.0


@router.post("/speech/analyze")
def analyze_speech(
    payload: SpeechAnalyzeRequest,
    current_user: models.User = Depends(get_current_user),
):
    cfg = ai_service.resolve_ai_config(current_user)
    return ai_service.analyze_speech_delivery(
        transcript=payload.transcript,
        duration_seconds=payload.duration_seconds,
        ai_config=cfg,
    )


@router.post("/speech/transcribe")
def transcribe_speech(
    file: UploadFile = File(...),
    current_user: models.User = Depends(get_current_user),
):
    audio_bytes = file.file.read()
    if len(audio_bytes) > MAX_AUDIO_BYTES:
        raise HTTPException(status_code=413, detail="Audio file too large (max 25 MB).")
    cfg = ai_service.resolve_ai_config(current_user)
    transcript = ai_service.transcribe_audio(
        audio_bytes=audio_bytes,
        filename=file.filename or "recording.webm",
        mime_type=file.content_type or "audio/webm",
        ai_config=cfg,
    )
    return {"transcript": transcript}
