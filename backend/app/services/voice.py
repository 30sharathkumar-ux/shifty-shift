"""Configurable Speech-to-Text (STT) and Text-to-Speech (TTS) provider interfaces."""

from dataclasses import dataclass

import httpx

from app.core.config import get_settings

LANG_TO_SARVAM_CODE = {
    "en": "en-IN",
    "kn": "kn-IN",
    "hi": "hi-IN",
    "ml": "ml-IN",
}


class VoiceConfigError(RuntimeError):
    """Raised when audio STT is requested without a configured speech provider or fails."""


class VoiceEmptyTranscriptError(RuntimeError):
    """Raised when STT provider succeeded but audio contained no intelligible speech."""


@dataclass(frozen=True)
class SpeechConfigStatus:
    stt_provider_mode: str
    tts_provider_mode: str
    supported_languages: tuple[str, ...] = ("en", "kn", "hi", "ml")


def get_speech_status() -> SpeechConfigStatus:
    """Report actual configured speech capability without pretending unconfigured APIs work."""
    settings = get_settings()
    pref = settings.speech_provider.strip().lower()
    if pref in ("sarvam", "auto", "unconfigured") and settings.sarvam_api_key:
        return SpeechConfigStatus(
            stt_provider_mode="sarvam_configured",
            tts_provider_mode="sarvam_configured",
        )
    if pref in ("openai", "whisper", "auto", "unconfigured") and settings.openai_api_key:
        return SpeechConfigStatus(
            stt_provider_mode="openai_whisper_configured",
            tts_provider_mode="not_configured_text_only",
        )
    return SpeechConfigStatus(
        stt_provider_mode="not_configured_transcript_fallback",
        tts_provider_mode="not_configured_text_only",
    )


def transcribe_audio_bytes(
    *,
    audio_bytes: bytes,
    filename: str,
    content_type: str,
    language_hint: str | None = None,
) -> tuple[str, str, str]:
    """Transcribe uploaded audio bytes via Sarvam AI or OpenAI Whisper.

    Never fabricates transcripts when keys are absent or external providers error.
    Returns (transcript_text, detected_language, stt_provider_mode).
    """
    settings = get_settings()
    status_cfg = get_speech_status()
    lang_short = (language_hint or "en").strip().lower()
    if lang_short not in LANG_TO_SARVAM_CODE:
        lang_short = "en"
    clean_mime = (content_type or "audio/wav").split(";")[0].strip().lower() or "audio/wav"

    if status_cfg.stt_provider_mode == "sarvam_configured" and settings.sarvam_api_key:
        try:
            with httpx.Client(timeout=20.0) as client:
                resp = client.post(
                    "https://api.sarvam.ai/speech-to-text",
                    headers={"api-subscription-key": settings.sarvam_api_key},
                    files={"file": (filename or "voice.wav", audio_bytes, clean_mime)},
                    data={
                        "model": "saaras:v3",
                        "language_code": LANG_TO_SARVAM_CODE[lang_short],
                    },
                )
                if resp.status_code >= 400:
                    raise VoiceConfigError("Speech provider rejected the request")
                body = resp.json()
        except VoiceConfigError:
            raise
        except Exception as exc:
            raise VoiceConfigError("Speech provider unavailable") from exc

        transcript = str(body.get("transcript") or "").strip()
        if not transcript:
            raise VoiceEmptyTranscriptError(
                "No clear speech detected in the audio clip."
            )
        detected = str(body.get("language_code") or lang_short).split("-")[0].lower()
        return transcript, detected, "sarvam_configured"

    if status_cfg.stt_provider_mode == "openai_whisper_configured" and settings.openai_api_key:
        try:
            data = {"model": "whisper-1"}
            if language_hint:
                data["language"] = lang_short
            with httpx.Client(timeout=20.0) as client:
                resp = client.post(
                    "https://api.openai.com/v1/audio/transcriptions",
                    headers={"Authorization": f"Bearer {settings.openai_api_key}"},
                    files={"file": (filename or "voice.webm", audio_bytes, content_type)},
                    data=data,
                )
                resp.raise_for_status()
                body = resp.json()
        except Exception as exc:
            raise VoiceConfigError("Speech provider unavailable") from exc

        transcript = str(body.get("text") or "").strip()
        if not transcript:
            raise VoiceEmptyTranscriptError(
                "No clear speech detected in the audio clip."
            )
        return transcript, lang_short, "openai_whisper_configured"

    raise VoiceConfigError(
        "Voice audio STT requires SARVAM_API_KEY or OPENAI_API_KEY. Use Browser Web Speech mic capture or pasted transcript fallback."
    )


def synthesize_speech_base64(*, text: str, language: str = "en") -> str | None:
    """Synthesize speech audio (base64 WAV) via Sarvam TTS when configured; returns None otherwise."""
    settings = get_settings()
    status_cfg = get_speech_status()
    if status_cfg.tts_provider_mode != "sarvam_configured" or not settings.sarvam_api_key:
        return None
    import re

    spoken = (text or "").replace("•", "").replace("·", ",").strip()
    spoken = re.sub(r"\s*\n+\s*", ". ", spoken)
    spoken = re.sub(r"\.\s*\.", ".", spoken)
    clean_text = spoken[:500]
    if not clean_text:
        return None

    lang_short = (language or "en").strip().lower()
    target_code = LANG_TO_SARVAM_CODE.get(lang_short, "en-IN")
    try:
        with httpx.Client(timeout=15.0) as client:
            resp = client.post(
                "https://api.sarvam.ai/text-to-speech",
                headers={"api-subscription-key": settings.sarvam_api_key},
                json={"text": clean_text, "target_language_code": target_code},
            )
            resp.raise_for_status()
            audios = resp.json().get("audios") or []
            return str(audios[0]) if audios else None
    except Exception:
        return None
