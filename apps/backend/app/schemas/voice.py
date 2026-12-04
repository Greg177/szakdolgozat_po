from enum import Enum
from pydantic import BaseModel

class VoiceState(str, Enum):
    IDLE = "idle"
    LISTENING = "listening"
    RECORDING = "recording"
    PROCESSING = "processing"
    SPEAKING = "speaking"

class VoiceStatusResponse(BaseModel):
    state: VoiceState
    last_transcript: str | None = None
    last_response: str | None = None
    wake_word_paused: bool = False

class WakeWordRequest(BaseModel):
    paused: bool
class DictationResponse(BaseModel):
    text: str