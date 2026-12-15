"""Voice utterance and speech provider status endpoints."""

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_worker
from app.core.database import get_db
from app.models.tables import Worker
from app.schemas.common import NonNegativeMoney
from app.schemas.copilot import (
    CopilotIntent,
    CopilotQueryRequest,
    CopilotQueryResponse,
    VoiceTextUtteranceRequest,
    VoiceUtteranceResponse,
)
from app.services.copilot import run_copilot_query
from app.services.voice import (
    VoiceConfigError,
    VoiceEmptyTranscriptError,
    get_speech_status,
    synthesize_speech_base64,
    transcribe_audio_bytes,
)

router = APIRouter(prefix="/voice", tags=["voice"])

MAX_AUDIO_BYTES = 10 * 1024 * 1024
ALLOWED_AUDIO_EXTS = (".wav", ".mp3", ".m4a", ".webm", ".ogg")
ALLOWED_AUDIO_TYPES = {
    "audio/wav",
    "audio/x-wav",
    "audio/mpeg",
    "audio/mp3",
    "audio/mp4",
    "audio/m4a",
    "audio/x-m4a",
    "audio/webm",
    "audio/ogg",
}


@router.get("/status")
def voice_provider_status() -> dict:
    """Report configured STT/TTS provider capability honestly."""
    cfg = get_speech_status()
    return {
        "stt_provider_mode": cfg.stt_provider_mode,
        "tts_provider_mode": cfg.tts_provider_mode,
        "supported_languages": list(cfg.supported_languages),
    }


@router.post("/utterance", response_model=VoiceUtteranceResponse)
def process_voice_utterance(
    payload: VoiceTextUtteranceRequest,
    current_worker: Worker = Depends(get_current_worker),
    db: Session = Depends(get_db),
) -> VoiceUtteranceResponse:
    """Process a voice/transcript utterance through the multilingual LangGraph copilot."""
    speech_cfg = get_speech_status()
    copilot_resp = run_copilot_query(
        db,
        worker=current_worker,
        request=CopilotQueryRequest(
            message=payload.transcript_text,
            language=payload.language_hint,
            available_cash=payload.available_cash,
            expected_income=payload.expected_income,
        ),
    )
    tts_audio = synthesize_speech_base64(
        text=copilot_resp.reply_text,
        language=copilot_resp.detected_language,
    )
    return VoiceUtteranceResponse(
        transcript_text=payload.transcript_text,
        detected_language=copilot_resp.detected_language,
        stt_provider_mode=speech_cfg.stt_provider_mode,
        tts_provider_mode=speech_cfg.tts_provider_mode,
        tts_audio_base64=tts_audio,
        copilot_response=copilot_resp,
    )


@router.post("/audio", response_model=VoiceUtteranceResponse)
async def process_voice_audio(
    file: UploadFile = File(...),
    language_hint: str | None = Form(default=None, min_length=2, max_length=32),
    available_cash: NonNegativeMoney | None = Form(default=None),
    expected_income: NonNegativeMoney | None = Form(default=None),
    current_worker: Worker = Depends(get_current_worker),
    db: Session = Depends(get_db),
) -> VoiceUtteranceResponse:
    """Transcribe an uploaded audio clip (when STT provider is keyed) and run the Copilot."""
    raw_content_type = (file.content_type or "").lower()
    content_type = raw_content_type.split(";")[0].strip()
    filename = (file.filename or "").lower()
    if content_type not in ALLOWED_AUDIO_TYPES and not filename.endswith(ALLOWED_AUDIO_EXTS):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only WAV, MP3, M4A, WEBM, or OGG audio files are accepted",
        )

    audio_bytes = await file.read(MAX_AUDIO_BYTES + 1)
    if len(audio_bytes) > MAX_AUDIO_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail="Uploaded audio file exceeds 10 MB size limit",
        )
    if len(audio_bytes) == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded audio file is empty",
        )

    try:
        transcript_text, detected_lang, stt_mode = transcribe_audio_bytes(
            audio_bytes=audio_bytes,
            filename=file.filename or "voice.webm",
            content_type=content_type or "audio/webm",
            language_hint=language_hint,
        )
    except VoiceEmptyTranscriptError:
        speech_cfg = get_speech_status()
        lang = (language_hint or "en").strip().lower()
        if lang not in ("en", "kn", "hi", "ml"):
            lang = "en"
        retry_replies = {
            "kn": (
                "ಕ್ಷಮಿಸಿ ಗೆಳೆಯ, ಮಾತು ಸ್ಪಷ್ಟವಾಗಿ ಕೇಳಿಸಲಿಲ್ಲ!\n"
                "• ದಯವಿಟ್ಟು ಮೈಕ್ ಹತ್ತಿರ ಮಾತನಾಡಿ\n"
                "• ನಾನು ಮತ್ತೆ ಕೇಳಿಸಿಕೊಳ್ಳುತ್ತಿದ್ದೇನೆ"
            ),
            "hi": (
                "माफ़ करना दोस्त, आवाज़ साफ सुनाई नहीं दी!\n"
                "• कृपया माइक के थोड़ा पास बोलें\n"
                "• मैं फिर से सुन रहा हूँ"
            ),
            "ml": (
                "ക്ഷമിക്കൂ സുഹൃത്തേ, ശബ്ദം വ്യക്തമായി കേട്ടില്ല!\n"
                "• മൈക്കിന് അടുത്ത് നിന്ന് സംസാരിക്കൂ\n"
                "• ഞാൻ വീണ്ടും കേൾക്കുന്നുണ്ട്"
            ),
            "en": (
                "Didn't quite catch that, friend!\n"
                "• Try speaking a little closer to your mic\n"
                "• I'm listening again now"
            ),
        }
        retry_reply = retry_replies.get(lang, retry_replies["en"])
        tts_audio = synthesize_speech_base64(text=retry_reply, language=lang)
        return VoiceUtteranceResponse(
            transcript_text="",
            detected_language=lang,
            stt_provider_mode=speech_cfg.stt_provider_mode,
            tts_provider_mode=speech_cfg.tts_provider_mode,
            tts_audio_base64=tts_audio,
            copilot_response=CopilotQueryResponse(
                intent=CopilotIntent.GENERAL_HELP,
                detected_language=lang,
                reply_text=retry_reply,
                requires_confirmation=False,
                llm_provider_used="deterministic_fallback",
            ),
        )
    except VoiceConfigError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc

    speech_cfg = get_speech_status()
    copilot_resp = run_copilot_query(
        db,
        worker=current_worker,
        request=CopilotQueryRequest(
            message=transcript_text,
            language=language_hint or detected_lang,
            available_cash=available_cash,
            expected_income=expected_income,
        ),
    )
    tts_audio = synthesize_speech_base64(
        text=copilot_resp.reply_text,
        language=copilot_resp.detected_language,
    )
    return VoiceUtteranceResponse(
        transcript_text=transcript_text,
        detected_language=copilot_resp.detected_language,
        stt_provider_mode=stt_mode,
        tts_provider_mode=speech_cfg.tts_provider_mode,
        tts_audio_base64=tts_audio,
        copilot_response=copilot_resp,
    )
