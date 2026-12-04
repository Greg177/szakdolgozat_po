import logging

from fastapi import APIRouter, Request, Response, status

from app.core.orchestrator_access import get_orchestrator
from app.schemas.voice import DictationResponse, VoiceStatusResponse, WakeWordRequest

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api", tags=["voice"])

@router.get("/voice-status", response_model=VoiceStatusResponse)
def get_voice_status(request: Request) -> VoiceStatusResponse:
    orchestrator = request.app.state.orchestrator
    return VoiceStatusResponse(
        state=orchestrator.get_state(),
        last_transcript = orchestrator.get_last_transcript(),
        last_response = orchestrator.get_last_response(),
        wake_word_paused = orchestrator.wake_word_paused(),
    )

@router.post("/voice/dictate", response_model = DictationResponse)
def dictate(request: Request) -> DictationResponse:
    orchestrator = get_orchestrator(request)

    if orchestrator is None:
        return DictationResponse(text = "")

    try:
        return DictationResponse(text = orchestrator.dictate())
    except Exception:
        logger.exception("A gombos hangbevitel hibara futott.")
        return DictationResponse(text = "")

@router.post("/voice/dictate/cancel", status_code = status.HTTP_204_NO_CONTENT)
def cancel_dictation(request: Request) -> Response:
    orchestrator = get_orchestrator(request)

    if orchestrator is not None:
        try:
            orchestrator.cancel_dictation()
        except Exception:
            logger.exception("A hangbevitel megszakitasa hibara futott.")

    return Response(status_code = status.HTTP_204_NO_CONTENT)

@router.post("/voice/wake-word", status_code = status.HTTP_204_NO_CONTENT)
def set_wake_word(body: WakeWordRequest, request: Request) -> Response:
    orchestrator = get_orchestrator(request)

    if orchestrator is not None:
        orchestrator.pause_wake_word(body.paused)

    return Response(status_code = status.HTTP_204_NO_CONTENT)