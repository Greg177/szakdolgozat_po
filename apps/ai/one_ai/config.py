from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

ENV_FILE = Path(__file__).resolve().parents[1] / ".env"

class AiSettings(BaseSettings):
    voice_enabled: bool = True
    input_device_name: str | None = None
    input_gain: float = Field(default = 1.0, gt = 0.0)
    mic_watchdog_timeout_sec: float = Field(default = 3.0, gt = 0.0)
    mic_named_wait_sec: float = Field(default = 30.0, ge = 0.0)
    preroll_sec: float = Field(default = 0.5, ge = 0.0)

    wake_word_model: str = "hey_jarvis"
    wake_word_threshold: float = Field(default = 0.5, ge = 0.0, le = 1.0)
    wake_word_patience: int = Field(default = 1, ge = 1)
    wake_rearm_sec: float = Field(default = 2.0, ge = 0.0)
    inference_framework: Literal["onnx", "tflite"] = "onnx"
    strip_wake_word: bool = True

    silence_threshold: float = Field(default = 0.5, ge = 0.0, le = 1.0)
    silence_duration_sec: float = Field(default = 0.68, gt = 0.0)
    max_utterance_sec: float = Field(default = 15.0, gt = 0.0)
    speech_start_timeout_sec: float = Field(default = 4.0, gt = 0.0)

    stt_model: str = "large-v3"
    stt_cpu_fallback_model: str = "small"
    stt_compute_type: str = "int8_float16"
    stt_cpu_compute_type: str = "int8"
    stt_cpu_threads: int = Field(default = 4, ge = 1)
    stt_language: str = "hu"
    stt_beam_size: int = Field(default = 1, ge = 1)
    stt_idle_unload_sec: float = Field(default = 1800.0, gt = 0.0)
    stt_force_cpu: bool = False
    stt_data_dir: str = ""

    llm_enabled: bool = True
    llm_base_url: str = "http://127.0.0.1:11434"
    llm_model: str = "gemma4-e4b:latest"
    llm_timeout_sec: float = Field(default = 45.0, gt = 0.0)
    llm_keep_alive: str = "30m"
    llm_temperature: float = Field(default = 0.0, ge = 0.0, le = 2.0)
    llm_num_predict: int = Field(default = 256, ge = 16)
    llm_disable_thinking: bool = True
    llm_history_turns: int = Field(default = 3, ge = 0)
    llm_history_ttl_sec: float = Field(default = 300.0, gt = 0.0)

    file_search_extra_roots: str = ""
    file_search_max_results: int = Field(default = 10, ge = 1)
    file_search_timeout_sec: float = Field(default = 5.0, gt = 0.0)
    file_search_max_depth: int = Field(default = 6, ge = 1)

    system_command_confirm_sec: float = Field(default = 30.0, gt = 0.0)

    piper_enabled: bool = True
    piper_voice: str = "hu_HU-imre-medium"
    piper_data_dir: str = ""
    piper_length_scale: float | None = None
    piper_volume: float = Field(default = 1.0, gt = 0.0)

    model_config = SettingsConfigDict(
        env_file = ENV_FILE,
        env_prefix = "ONE_AI_",
        extra = "ignore",
    )


@lru_cache
def get_ai_settings() -> AiSettings:
    return AiSettings()