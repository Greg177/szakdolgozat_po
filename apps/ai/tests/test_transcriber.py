import subprocess
import sys

import numpy as np
import pytest

from one_ai.stt import transcriber as transcriber_module
from one_ai.stt.transcriber import (
    Transcription, 
    WhisperTranscriber,
    WhisperUnavailableError,
    )

def run_in_subprocess(code: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-c", code], capture_output = True, text = True, timeout = 120
    )

def test_importing_the_pipeline_does_not_load_faster_whisper():
    code = (
        "import sys\n"
        "import one_ai.pipeline\n"
        "sys.exit(1 if 'faster_whisper' in sys.modules else 0)\n"
    )
    result = run_in_subprocess(code)

    assert result.returncode == 0, (
        "A one_ai.pipeline importja behuzta a faster_whisper-t -> egy natív DLL hibaja "
        f"ujra nemava tenne az egesz hangfigyelest.\n{result.stderr}"
    )

def test_a_blocked_faster_whisper_gives_a_clear_error_only_when_used():
    code = (
        "import sys\n"
        "class Blocker:\n"
        "    def find_spec(self, name, path = None, target = None):\n"
        "        if name == 'faster_whisper' or name.startswith('faster_whisper.'):\n"
        "            raise ImportError('DLL load failed while importing context')\n"
        "        return None\n"
        "sys.meta_path.insert(0, Blocker())\n"
        "from one_ai.stt.transcriber import WhisperTranscriber, WhisperUnavailableError\n"
        "transcriber = WhisperTranscriber()\n"
        "try:\n"
        "    transcriber.load()\n"
        "except WhisperUnavailableError as error:\n"
        "    assert 'PyAV' in str(error), str(error)\n"
        "    assert 'DLL load failed' in str(error), str(error)\n"
        "    sys.exit(0)\n"
        "sys.exit(1)\n"
    )
    result = run_in_subprocess(code)

    assert result.returncode == 0, result.stderr

def test_empty_audio_never_touches_the_model():
    transcriber = WhisperTranscriber()

    result = transcriber.transcribe(np.zeros(0, dtype = np.int16))

    assert result == Transcription(text = "", language = "hu", duration_sec = 0.0)
    assert transcriber.is_loaded is False

class RecordingModel:
    calls: list[tuple[str, dict]] = []

    def __init__(self, model_size: str, **kwargs) -> None:
        RecordingModel.calls.append((model_size, kwargs))

    def transcribe(self, *args, **kwargs):
        return iter(()), None

class ExplodingModel:
    def __init__(self, model_size: str, **kwargs) -> None:
        raise OSError(f"Nincs ilyen modell a lemezen: {model_size}")

def use_model_class(monkeypatch, model_class: type) -> None:
    monkeypatch.setattr(transcriber_module, "_model_class", model_class)

def test_the_model_is_never_downloaded_at_runtime(monkeypatch):
    RecordingModel.calls = []
    use_model_class(monkeypatch, RecordingModel)

    WhisperTranscriber(
        model_size = "large-v3", data_dir = "G:/models/whisper"
    ).load()

    model_size, kwargs = RecordingModel.calls[0]
    assert model_size == "large-v3"
    assert kwargs["local_files_only"] is True
    assert kwargs["download_root"] == "G:/models/whisper"

def test_the_cpu_fallback_obeys_the_same_location_rules(monkeypatch):
    RecordingModel.calls = []
    use_model_class(monkeypatch, RecordingModel)

    WhisperTranscriber(
        cpu_fallback_model = "small", data_dir = "G:/models/whisper", force_cpu = True
    ).load()

    model_size, kwargs = RecordingModel.calls[0]
    assert model_size == "small"
    assert kwargs["local_files_only"] is True
    assert kwargs["download_root"] == "G:/models/whisper"

def test_both_branches_get_identical_location_arguments():
    instance = WhisperTranscriber(data_dir = "G:/models/whisper")
    assert instance.location_kwargs() == {
        "download_root": "G:/models/whisper",
        "local_files_only": True,
    }

def test_an_empty_data_dir_means_the_default_cache():
    instance = WhisperTranscriber(data_dir = "")

    assert instance.location_kwargs()["download_root"] is None

def test_a_missing_model_names_the_download_tool(monkeypatch):
    use_model_class(monkeypatch, ExplodingModel)
    instance = WhisperTranscriber(
        cpu_fallback_model = "small", data_dir = "G:/models/whisper", force_cpu = True
    )

    with pytest.raises(WhisperUnavailableError) as raised:
        instance.load()

    message = str(raised.value)
    assert "small" in message
    assert "G:/models/whisper" in message
    assert "python -m tools.modell_letoltes" in message

def test_downloading_is_possible_only_be_asking_for_it(monkeypatch):
    RecordingModel.calls = []
    use_model_class(monkeypatch, RecordingModel)

    WhisperTranscriber(local_files_only = False).load()

    assert RecordingModel.calls[0][1]["local_files_only"] is False

class FakeInfo:
    language = "hu"

class PromptRecordingModel:
    kwargs: dict = {}

    def __init__(self, model_size: str, **kwargs) -> None:
        pass

    def transcribe(self, samples, **kwargs):
        PromptRecordingModel.kwargs = kwargs
        return iter(()), FakeInfo()

def transcribe_with(monkeypatch, initial_prompt):
    PromptRecordingModel.kwargs = {}
    use_model_class(monkeypatch, PromptRecordingModel)

    WhisperTranscriber(force_cpu = True).transcribe(
        np.zeros(16, dtype = np.int16), initial_prompt = initial_prompt
    )

    return PromptRecordingModel.kwargs

def test_prompt_reaches_model(monkeypatch):
    kwargs = transcribe_with(monkeypatch, "Igen. Nem.")

    assert kwargs["initial_prompt"] == "Igen. Nem."

def test_without_prompt_model_gets_none(monkeypatch):
    kwargs = transcribe_with(monkeypatch, None)

    assert kwargs["initial_prompt"] is None