import logging
from dataclasses import dataclass

import numpy as np
from openwakeword.vad import VAD

from one_ai.audio.constants import SAMPLE_RATE, VAD_FRAME_SAMPLES

logger = logging.getLogger(__name__)

@dataclass(frozen = True)
class SilenceState:
    speech_detected: bool
    speech_started: bool
    silence_sec: float
    silence_reached: bool

class SilenceDetector:
    def __init__(
            self,
            threshold: float = 0.5,
            silence_duration_sec: float = 0.68,
            frame_samples: int = VAD_FRAME_SAMPLES,
            sample_rate: int = SAMPLE_RATE,
            vad: VAD | None = None,
    ) -> None:
        self._vad = vad if vad is not None else VAD()
        self._threshold = threshold
        self._frame_samples = frame_samples
        self._sample_rate = sample_rate
        self._silence_limit_samples = int(round(silence_duration_sec * sample_rate))
        self._silence_samples = 0
        self._speech_started = False

    @property
    def speech_started(self) -> bool:
        return self._speech_started

    @property
    def silence_sec(self) -> float:
        return self._silence_samples / self._sample_rate

    @property
    def silence_limit_samples(self) -> int:
        return self._silence_limit_samples

    def reset(self) -> None:
        self._silence_samples = 0
        self._speech_started = False
        self._vad.reset_states()

    def process(self, frame: np.ndarray) -> SilenceState:
        if frame.size == 0 or frame.size % self._frame_samples != 0:
            raise ValueError(
                f"A keret merete ({frame.size}) a VAD keretmeret ({self._frame_samples}) "
                "egesz szamu tobbszorose kell legyen."
            )
        speech_detected = False
        silence_reached = False

        for start in range(0, frame.size, self._frame_samples):
            chunk = frame[start:start + self._frame_samples]
            score = float(self._vad.predict(chunk, frame_size = self._frame_samples))

            if score >= self._threshold:
                speech_detected = True
                self._speech_started = True
                self._silence_samples = 0
                continue

            if not self._speech_started:
                continue

            self._silence_samples += self._frame_samples

            if self._silence_samples >= self._silence_limit_samples:
                silence_reached = True
                break

        return SilenceState(
            speech_detected = speech_detected,
            speech_started = self._speech_started,
            silence_sec = self.silence_sec,
            silence_reached = silence_reached,
        )