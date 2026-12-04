import pytest
from pydantic import ValidationError

from one_ai.config import AiSettings

def test_defaults_follow_documentation():
    settings = AiSettings(_env_file = None)

    assert settings.silence_duration_sec == 0.68
    assert settings.stt_language == "hu"
    assert settings.inference_framework == "onnx"
    assert settings.stt_data_dir == ""

def test_read_prefixed_environment_variables(monkeypatch):
    monkeypatch.setenv("ONE_AI_STT_MODEL", "medium")
    monkeypatch.setenv("ONE_AI_SILENCE_DURATION_SEC", "1.2")

    settings = AiSettings(_env_file = None)

    assert settings.stt_model == "medium"
    assert settings.silence_duration_sec == 1.2

def test_ignore_unprefixed_backend_variables(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://localhost/one")

    settings = AiSettings(_env_file = None)

    assert not hasattr(settings, "database_url")

@pytest.mark.parametrize(
    "field, value",
    [
        ("ONE_AI_WAKE_WORD_THRESHOLD", "1.5"),
        ("ONE_AI_SILENCE_THRESHOLD", "-0.1"),
        ("ONE_AI_SILENCE_DURATION_SEC", "0"),
        ("ONE_AI_INFERENCE_FRAMEWORK", "onnnx"),
        ("ONE_AI_STT_BEAM_SIZE", "0"),
        ("ONE_AI_INPUT_GAIN", "0"),
    ],
)
def test_invalid_values_fail_at_startup(monkeypatch, field, value):
    monkeypatch.setenv(field, value)

    with pytest.raises(ValidationError):
        AiSettings(_env_file = None)