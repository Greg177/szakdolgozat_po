from uuid import uuid4

from app.core.orchestrator import Orchestrator
from app.schemas.voice import VoiceState

class FakeIntent:
    value = "app_open"

class FakeResult:
    def __init__(self, text: str) -> None:
        self.text = text
        self.intent = FakeIntent()
        self.ok = True

class FakeExchange:
    def __init__(self, request: str, answer: str) -> None:
        self.request = request
        self.result = FakeResult(answer)

class FakeTranscription:
    def __init__(self, text: str) -> None:
        self.text = text

class FakeRecorder:
    def __init__(self, current_id = None) -> None:
        self.records: list[tuple[str, str]] = []
        self.adopted: list[object] = []
        self._current_id = current_id

    def record(self, request: str, answer: str) -> None:
        self.records.append((request, answer))

    def adopt(self, session_id) -> None:
        self.adopted.append(session_id)

    def current_session_id(self):
        return self._current_id

def build_orchestrator() -> tuple[Orchestrator, FakeRecorder]:
    recorder = FakeRecorder()
    orchestrator = Orchestrator()
    orchestrator._voice_sessions = recorder
    return orchestrator, recorder

def test_nothing_is_known_before_the_first_exchange():
    orchestrator, _ = build_orchestrator()

    assert orchestrator.get_last_transcript() is None
    assert orchestrator.get_last_response() is None
    assert orchestrator.get_state() is VoiceState.IDLE

def test_the_transcript_is_remembered():
    orchestrator, _ = build_orchestrator()

    orchestrator._on_transcription(FakeTranscription("Jarvis, halkitsd le"))

    assert orchestrator.get_last_transcript() == "Jarvis, halkitsd le"

def test_the_answer_is_remembered_and_saved_into_chat():
    orchestrator, recorder = build_orchestrator()

    orchestrator._on_response(FakeExchange("halkitsd le", "Halkítok."))

    assert orchestrator.get_last_response() == "Halkítok."
    assert recorder.records == [("halkitsd le", "Halkítok.")]

def test_the_state_change_maps_the_pipeline_state():
    orchestrator, _ = build_orchestrator()

    class FakePipelineState:
        value = "speaking"

    orchestrator._on_voice_state_change(FakePipelineState())

    assert orchestrator.get_state() is VoiceState.SPEAKING

def test_an_unknown_state_is_ignored_instead_of_crashing():
    orchestrator, _ = build_orchestrator()

    class FakeState:
        value = "nincs-ilyen-allapot"

    orchestrator._on_voice_state_change(FakeState())

    assert orchestrator.get_state() is VoiceState.IDLE

class FakeDialog:
    def __init__(self, error: Exception | None = None) -> None:
        self._error = error
        self.texts: list[str] = []
        self.closed = False

    def handle(self, text: str):
        self.texts.append(text)

        if self._error is not None:
            raise self._error

        return FakeExchange(text, "Rendben.")

    def close(self) -> None:
        self.closed = True

def test_a_typed_question_through_the_dialog_manager():
    orchestrator, _ = build_orchestrator()
    dialog = FakeDialog()
    orchestrator._dialog = dialog

    exchange = orchestrator.handle_text("mennyi ketto meg ketto")

    assert dialog.texts == ["mennyi ketto meg ketto"]
    assert exchange.result.text == "Rendben."

def test_without_a_chain_there_is_no_answer():
    orchestrator, _ = build_orchestrator()
    orchestrator._dialog = None

    assert orchestrator.handle_text("szia") is None

def test_a_failing_chain_does_not_reach_the_endpoint():
    orchestrator, _ = build_orchestrator()
    orchestrator._dialog = FakeDialog(error = RuntimeError("ollama"))

    assert orchestrator.handle_text("szia") is None

def test_stopping_closes_the_dialog_manager():
    orchestrator, _ = build_orchestrator()
    dialog = FakeDialog()
    orchestrator._dialog = dialog
    orchestrator._running = True

    orchestrator.stop()

    assert dialog.closed is True
    assert orchestrator._dialog is None

def test_the_orchestrator_exposes_what_the_chat_router_calls():
    assert callable(getattr(Orchestrator, "adopt_session", None))

def test_adopting_a_session_reaches_the_recorder():
    session_id = uuid4()
    orchestrator, recorder = build_orchestrator()

    orchestrator.adopt_session(session_id)

    assert recorder.adopted == [session_id]

def test_the_orchestrator_exposes_what_the_sessions_router_calls():
    assert callable(getattr(Orchestrator, "current_session_id", None))

def test_the_current_conversation_comes_from_the_recorder():
    session_id = uuid4()
    orchestrator, _ = build_orchestrator()
    orchestrator._voice_sessions = FakeRecorder(current_id = session_id)

    assert orchestrator.current_session_id() == session_id

class FakePipeline:
    def __init__(self, text: str | None = "szia") -> None:
        self._text = text

    def dictate(self) -> str | None:
        return self._text

def test_dicated_text_comes_from_pipeline():
    orchestrator, _ = build_orchestrator()
    orchestrator._voice_pipeline = FakePipeline("Nyisd meg a jegyzettombot")

    assert orchestrator.dictate() == "Nyisd meg a jegyzettombot"

def test_without_pipeline_dictation_empty():
    orchestrator, _ = build_orchestrator()
    orchestrator._voice_pipeline = None

    assert orchestrator.dictate() == ""

def test_refused_dictation_empty_text():
    orchestrator, _ = build_orchestrator()
    orchestrator._voice_pipeline = FakePipeline(None)

    assert orchestrator.dictate() == ""

class FakeLlmClient:
    def __init__(self, model: str) -> None:
        self.model = model
    
    def available_models(self):
        return ["gemma4-e4b:latest", "qwen3.5:9b"]

    def models_on_cpu(self):
        return {"qwen3.5:9b"}

class ModelDialog:
    def __init__(self, model: str) -> None:
        self.llm_client = FakeLlmClient(model)

def test_selected_model_reaches_running_chain():
    orchestrator, _ = build_orchestrator()
    orchestrator._dialog = ModelDialog("gemma4-e4b:latest")

    orchestrator.select_llm_model("qwen3.5:9b")

    assert orchestrator._dialog.llm_client.model == "qwen3.5:9b"
    assert orchestrator.current_llm_model() == "qwen3.5:9b"
    assert orchestrator.installed_models() == ["gemma4-e4b:latest", "qwen3.5:9b"]
    assert orchestrator.models_on_cpu() == {"qwen3.5:9b"}

def test_fresh_start_reports_no_model():
    orchestrator, _ = build_orchestrator()
    orchestrator._dialog = ModelDialog("")

    assert orchestrator._dialog.llm_client.model == ""
    assert orchestrator.current_llm_model() is None

def test_without_chain_no_model_known():
    orchestrator, _ = build_orchestrator()

    orchestrator.select_llm_model("qwen3.5:9b")

    assert orchestrator.current_llm_model() is None
    assert orchestrator.installed_models() == []

def test_saved_model_handed_to_chain(monkeypatch):
    import one_ai.dialog

    recieved = []
    monkeypatch.setattr(one_ai.dialog, "build_dialog_manager", lambda **kwargs: recieved.append(kwargs))

    Orchestrator(llm_model= "qwen3.5:9b")._start_dialog()

    assert recieved == [{"llm_model": "qwen3.5:9b", "llm_base_url": "http://127.0.0.1:11435"}]

class FakeOllamaServer:
    def __init__(self) -> None:
        self.started: list[str] = []

    def start(self, models_dir: str) -> None:
        self.started.append(models_dir)

def test_new_models_folder_restarts_ollama():
    orchestrator, _ = build_orchestrator()
    server = FakeOllamaServer()
    orchestrator._ollama_server = server
    orchestrator._dialog = ModelDialog("gemma4-e4b:latest")

    orchestrator.set_models_dir("D:/ollama/models")

    assert server.started == ["D:/ollama/models"]
    assert orchestrator.current_models_dir() == "D:/ollama/models"
    assert orchestrator.current_llm_model() is None

def test_without_saved_folder_ollama_wont_start():
    orchestrator, _ = build_orchestrator()
    server = FakeOllamaServer()
    orchestrator._ollama_server = server

    orchestrator._start_ollama_server()

    assert server.started == []

def test_saved_folder_starts_own_ollama():
    orchestrator = Orchestrator(models_dir= "G:/models")
    server = FakeOllamaServer()
    orchestrator._ollama_server = server

    orchestrator._start_ollama_server()

    assert server.started == ["G:/models"]