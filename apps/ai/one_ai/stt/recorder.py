import logging
from collections.abc import Callable
from dataclasses import dataclass

import numpy as np

from one_ai.audio.constants import SAMPLE_RATE
from one_ai.stt.vad import SilenceDetector

logger = logging.getLogger(__name__)

FrameReader = Callable[[], np.ndarray | None]
StopPredicate = Callable[[], bool]

END_REASON_SILENCE = "silence"
END_REASON_MAX_DURATION = "max_duration"
END_REASON_NO_SPEECH = "no_speech"
END_REASON_NO_AUDIO = "no_audio"
END_REASON_CANCELLED = "cancelled"

@dataclass(frozen = True)
class Utterance:
    audio: np.ndarray
    duration_sec: float
    end_reason: str

    @property
    def has_speech(self) -> bool:
        return self.end_reason in (END_REASON_SILENCE, END_REASON_MAX_DURATION)

class UtteranceRecorder:
    def __init__(
            self,
            silence_detector: SilenceDetector,
            max_utterance_sec: float = 15.0,
            speech_start_timeout_sec: float = 4.0,
            sample_rate: int = SAMPLE_RATE,
    ) -> None:
        self._silence_detector = silence_detector
        self._sample_rate = sample_rate
        self._max_samples = int(max_utterance_sec * sample_rate)
        self._start_timeout_samples = int(speech_start_timeout_sec * sample_rate)

    def record(
            self,
            read_frame: FrameReader,
            preroll: np.ndarray | None = None,
            should_stop: StopPredicate | None = None,
    ) -> Utterance:
        self._silence_detector.reset()

        chunks: list[np.ndarray] = []
        if preroll is not None and preroll.size > 0:
            chunks.append(preroll)

        recorded_samples = 0
        end_reason = END_REASON_NO_AUDIO

        while True:
            if should_stop is not None and should_stop():
                end_reason = END_REASON_CANCELLED
                break

            frame = read_frame()
            if frame is None:
                end_reason = END_REASON_NO_AUDIO
                break

            chunks.append(frame)
            recorded_samples += frame.size

            state = self._silence_detector.process(frame)

            if state.silence_reached:
                end_reason = END_REASON_SILENCE
                break

            if not state.speech_started and recorded_samples >= self._start_timeout_samples:
                end_reason = END_REASON_NO_SPEECH
                break

            if recorded_samples >= self._max_samples:
                end_reason = END_REASON_MAX_DURATION
                break

        audio = np.concatenate(chunks) if chunks else np.zeros(0, dtype = np.int16)

        return Utterance(
            audio = audio,
            duration_sec = audio.size / self._sample_rate,
            end_reason = end_reason,
        )