import numpy as np

from one_ai.audio.constants import INT16_MAX, SAMPLE_RATE

SPEECH_PEAK_RATIO = 0.1

class FakeVad:
    def __init__(self) -> None:
        self.reset_calls = 0

    def predict(self, chunk: np.ndarray, frame_size: int = 640) -> float:
        peak = float(np.max(np.abs(chunk))) if chunk.size else 0.0
        return 1.0 if peak >= INT16_MAX * SPEECH_PEAK_RATIO else 0.0

    def reset_states(self) -> None:
        self.reset_calls += 1

def speech_frame(samples: int) -> np.ndarray:
    time_axis = np.arange(samples)
    wave = np.sin(2 * np.pi * 220 * time_axis / SAMPLE_RATE)
    return (wave * INT16_MAX * 0.5).astype(np.int16)

def silent_frame(samples: int) -> np.ndarray:
    return np.zeros(samples, dtype = np.int16)

class FakeOpenWakeWordModel:
    def __init__(self, model_name: str = "one", scores: list[float] | None = None) -> None:
        self.models = {model_name: object()}
        self._model_name = model_name
        self._scores = list(scores or [])
        self._index = 0
        self.reset_calls = 0

    def predict(self, frame, patience = None, threshold = None):
        self.last_patience = patience
        self.last_threshold = threshold
        score = self._scores[self._index] if self._index < len(self._scores) else 0.0
        self._index += 1
        return {self._model_name: score}

    def reset(self) -> None:
        self.reset_calls += 1

class FakeOllamaClient:
    def __init__(
            self,
            responses: list | None = None,
    ) -> None:
        self.model = "teszt-modell"
        self._responses = list(responses or [])
        self._index = 0
        self.calls: list[tuple[list[dict[str, str]], dict]] = []

    def chat_json(
            self,
            messages,
            json_schema,
            model = None
    ):
        self.calls.append((messages, json_schema, model))

        if self._index >= len(self._responses):
            raise AssertionError("A FakeOllamaClient tobb hivast kapott, mint amennyi valasz be lett allitva.")

        response = self._responses[self._index]
        self._index += 1

        if isinstance(response, Exception):
            raise response

        return response