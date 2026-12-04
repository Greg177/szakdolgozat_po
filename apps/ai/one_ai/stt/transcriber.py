from __future__ import annotations

import gc
import logging
import threading
import time
from dataclasses import dataclass
from typing import TYPE_CHECKING

import numpy as np

from one_ai.audio.constants import INT16_SCALE, SAMPLE_RATE
from one_ai.bootstrap import prepare_cuda_dll_path

if TYPE_CHECKING:
    from faster_whisper import WhisperModel

logger = logging.getLogger(__name__)

WARMUP_SECONDS = 3
DEVICE_CUDA = "cuda"
DEVICE_CPU = "cpu"
DEFAULT_CACHE_LABEL = "a HuggingFace gyorsitotar"
DOWNLOAD_COMMAND = "python -m tools.modell_letoltes"

_model_class: type | None = None

class WhisperUnavailableError(RuntimeError):
    pass

def load_model_class() -> type:
    global _model_class

    if _model_class is not None:
        return _model_class

    try:
        from faster_whisper import WhisperModel as LoadedWhisperModel
    except Exception as error:
        raise WhisperUnavailableError(
            f"A faster-whisper nem toltheto be: {error}. Telepitve van-e a csomag "
            "(pip install -e apps/ai), es engedi-e a rendszer a natív fuggoseget (PyAV / av)?"
        ) from error

    _model_class = LoadedWhisperModel
    return _model_class

@dataclass(frozen = True)
class Transcription:
    text: str
    language: str
    duration_sec: float

    @property
    def is_empty(self) -> bool:
        return not self.text

class WhisperTranscriber:
    def __init__(
            self,
            model_size: str = "large-v3",
            cpu_fallback_model: str = "small",
            compute_type: str = "int8_float16",
            cpu_compute_type: str = "int8",
            cpu_threads: int = 4,
            language: str = "hu",
            beam_size: int = 1,
            idle_unload_sec: float = 1800.0,
            force_cpu: bool = False,
            data_dir: str = "",
            local_files_only: bool = True,
    ) -> None:
        self._model_size = model_size
        self._cpu_fallback_model = cpu_fallback_model
        self._compute_type = compute_type
        self._cpu_compute_type = cpu_compute_type
        self._cpu_threads = cpu_threads
        self._language = language
        self._beam_size = beam_size
        self._idle_unload_sec = idle_unload_sec
        self._force_cpu = force_cpu
        self._data_dir = data_dir
        self._local_files_only = local_files_only

        self._model: WhisperModel | None = None
        self._device: str | None = None
        self._last_used_at = 0.0
        self._lock = threading.Lock()

    @property
    def device(self) -> str | None:
        return self._device

    @property
    def is_loaded(self) -> bool:
        return self._model is not None

    def load(self) -> None:
        with self._lock:
            self._ensure_model()

    def transcribe(self, audio: np.ndarray, initial_prompt: str | None = None) -> Transcription:
        duration_sec = audio.size / SAMPLE_RATE

        if audio.size == 0:
            return Transcription(text = "", language = self._language, duration_sec = 0.0)

        samples = self._to_float32(audio)

        with self._lock:
            model = self._ensure_model()
            self._last_used_at = time.monotonic()

        segments, info = model.transcribe(
            samples,
            language = self._language,
            initial_prompt = initial_prompt,
            beam_size = self._beam_size,
            best_of = 1,
            temperature = 0.0,
            vad_filter = False,
            condition_on_previous_text = False,
            without_timestamps = True,
        )

        parts = [segment.text.strip() for segment in segments if segment.text and segment.text.strip()]
        text = " ".join(parts).strip()

        logger.info("Transzkripcio (%.2f mp): '%s'", duration_sec, text)

        return Transcription(
            text = text,
            language = info.language or self._language,
            duration_sec = duration_sec,  
        )

    def unload_if_idle(self) -> bool:
        with self._lock:
            if self._model is None:
                return False
            if time.monotonic() - self._last_used_at < self._idle_unload_sec:
                return False

            logger.info("A Whisper tetlen -> modell elengedese, VRAM felszabaditasa.")
            self._model = None
            self._device = None

        gc.collect()
        return True

    def unload(self) -> None:
        with self._lock:
            self._model = None
            self._device = None
        gc.collect()

    @staticmethod
    def _to_float32(audio: np.ndarray) -> np.ndarray:
        if audio.dtype == np.float32:
            return audio
        return audio.astype(np.float32) / INT16_SCALE

    def _ensure_model(self) -> WhisperModel:
        if self._model is not None:
            return self._model

        model_class = load_model_class()
        prepare_cuda_dll_path()

        if self._force_cpu:
            model, device = self._create_cpu_model()
        else:
            try:
                logger.info(
                    "Whisper betoltese: %s (%s, %s, %s)", 
                    self._model_size, DEVICE_CUDA, self._compute_type, self._location_label(),

                )
                model = model_class(
                    self._model_size, 
                    device = DEVICE_CUDA, 
                    compute_type = self._compute_type,
                    **self.location_kwargs(),
                )
                device = DEVICE_CUDA
            except Exception as error:
                logger.warning("CUDA Whisper nem elerheto (%s) -> CPU tartalekra valtas.", error)
                model, device = self._create_cpu_model()

        self._warmup(model)

        self._model = model
        self._device = device
        self._last_used_at = time.monotonic()

        return model

    def _create_cpu_model(self) -> tuple[WhisperModel, str]:
        logger.info(
            "Whisper betoltese: %s (%s, %s, %s)", 
            self._cpu_fallback_model, DEVICE_CPU, self._cpu_compute_type, self._location_label(),
        )
        try:
            model = load_model_class()(
                self._cpu_fallback_model,
                device = DEVICE_CPU,
                compute_type = self._cpu_compute_type,
                cpu_threads = self._cpu_threads,
                **self.location_kwargs(),
            )
        except Exception as error:
            raise WhisperUnavailableError(
                self._missing_model_message(self._cpu_fallback_model, error)
            ) from error
        return model, DEVICE_CPU

    def location_kwargs(self) -> dict[str, str]:
        return {
            "download_root": self._data_dir or None,
            "local_files_only": self._local_files_only,
        }

    def _location_label(self) -> str:
        return self._data_dir or DEFAULT_CACHE_LABEL

    def _missing_model_message(self, model_size: str, error: Exception) -> str:
        return(
            f"A '{model_size}' Whisper modell nem toltheto be innen: "
            f"{self._location_label()} ({error}). A rendszer futas kozben szandekosan nem tolt le modellt -> futtasd le kérlek egyszer: "
            f"{DOWNLOAD_COMMAND}"
        )

    def _warmup(self, model: WhisperModel) -> None:
        logger.info("Whisper bemelegites (%d mp csend)...", WARMUP_SECONDS)
        silence = np.zeros(SAMPLE_RATE * WARMUP_SECONDS, dtype = np.float32)

        try:
            segments, _ = model.transcribe(
                silence,
                language = self._language,
                beam_size = 1,
                best_of = 1,
                temperature = 0.0,
                vad_filter = False,
                condition_on_previous_text = False,
                without_timestamps = True,  
            )
            for _ in segments:
                pass
        except Exception as error:
            logger.warning("Whisper bemelegites sikertelen: %s", error)

        logger.info("Whisper bemelegites kesz.")