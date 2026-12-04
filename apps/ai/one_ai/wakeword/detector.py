import logging
import time
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import openwakeword
from openwakeword.model import Model as OpenWakeWordModel
from openwakeword.utils import download_models

logger = logging.getLogger(__name__)

FEATURE_MODELS_ONLY = "__feature_models_only__"

@dataclass(frozen = True)
class WakeWordDetection:
    model_name: str
    score: float
    detected_at: float

class WakeWordDetector:
    def __init__(
            self,
            model: str = "hey_jarvis",
            threshold: float = 0.5,
            patience: int = 2,
            rearm_sec: float = 2.0,
            inference_framework: str = "onnx",
            open_wake_word_model: OpenWakeWordModel | None = None,
    ) -> None:
        self._threshold = threshold
        self._patience = patience
        self._rearm_sec = rearm_sec
        self._last_detection_at = 0.0
        self._consecutive_hits = 0

        if open_wake_word_model is not None:
            self._model = open_wake_word_model
        else:
            model_reference = self._ensure_models_available(model)
            self._model = OpenWakeWordModel(
                wakeword_models = [model_reference],
                inference_framework = inference_framework,
            )

        self._model_name = next(iter(self._model.models))

        logger.info(
            "Ebresztoszo modell betoltve: %s (kuszob=%.2f, patience=%d, framework=%s)",
            self._model_name, threshold, patience, inference_framework,
        )

    @property
    def model_name(self) -> str:
        return self._model_name

    @staticmethod
    def _ensure_models_available(model: str) -> str:
        if Path(model).exists():
            download_models([FEATURE_MODELS_ONLY])
            return model

        if model not in openwakeword.MODELS:
            available = ", ".join(sorted(openwakeword.MODELS))
            raise ValueError(
                f"Ismeretlen ebresztoszo modell: '{model}'. "
                f"Adj meg letezo fajlutvonalat, vagy valasz ezek kozul: {available}"
            )

        download_models([model])
        return model

    def process(self, frame: np.ndarray) -> WakeWordDetection | None:
        score = float(self._model.predict(frame)[self._model_name])

        if score < self._threshold:
            self._consecutive_hits = 0
            return None

        self._consecutive_hits += 1

        if self._consecutive_hits < self._patience:
            return None

        now = time.monotonic()
        if now - self._last_detection_at < self._rearm_sec:
            return None

        hits = self._consecutive_hits
        self._last_detection_at = now
        self.reset()

        logger.info(
            "Ebresztoszo felismerve: %s (%.3f, %d keret)", self._model_name, score, hits
        )
        return WakeWordDetection(model_name = self._model_name, score = score, detected_at = now)

    def reset(self) -> None:
        self._consecutive_hits = 0
        self._model.reset()