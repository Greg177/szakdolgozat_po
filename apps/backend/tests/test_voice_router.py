from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.error_handlers import register_error_handlers
from app.core.orchestrator import Orchestrator
from app.routers import voice

DICTATE_PATH = "/api/voice/dictate"
CANCEL_PATH = "/api/voice/dictate/cancel"

WAKE_WORD_PATH = "/api/voice/wake-word"
STATUS_PATH = "/api/voice-status"

class FakeOrchestrator:
    def __init__(self, text: str = "", robban: bool = False) -> None:
        self._text = text
        self._robban = robban
        self.hivasok = 0
        self.megszakitasok = 0

    def dictate(self) -> str:
        self.hivasok += 1

        if self._robban:
            raise RuntimeError("A hangoldal nem valaszol")

        return self._text

    def cancel_dictation(self) -> None:
        self.megszakitasok += 1

        if self._robban:
            raise RuntimeError("A hangoldal nem valaszol")

def build_client(orchestrator = "default") -> TestClient:
    app = FastAPI()
    register_error_handlers(app)
    app.include_router(voice.router)

    if orchestrator != "default":
        if orchestrator is not None:
            app.state.orchestrator = orchestrator

    else:
        app.state.orchestrator = FakeOrchestrator()

    return TestClient(app)

def test_dictated_text_comes_back():
    orchestrator = FakeOrchestrator(text = "Nyisd meg a jegyzettombot")
    client = build_client(orchestrator)

    response = client.post(DICTATE_PATH)

    assert response.status_code == 200
    assert response.json()["text"] == "Nyisd meg a jegyzettombot"
    assert orchestrator.hivasok == 1

def test_silecne_gives_an_empty_text():
    client = build_client(FakeOrchestrator(text = ""))

    response = client.post(DICTATE_PATH)

    assert response.status_code == 200
    assert response.json()["text"] == ""

def test_without_voice_the_request_is_still_served():
    client = build_client(orchestrator = None)

    response = client.post(DICTATE_PATH)

    assert response.status_code == 200
    assert response.json()["text"] == ""

def test_failing_voice_does_not_break_request():
    client = build_client(FakeOrchestrator(robban = True))

    response = client.post(DICTATE_PATH)

    assert response.status_code == 200
    assert response.json()["text"] == ""

def test_orchestrator_exposes_voice_router_calls():
    assert callable(getattr(Orchestrator, "dictate", None))

def test_cancel_reaches_voice_side():
    orchestrator = FakeOrchestrator()
    client = build_client(orchestrator)

    response = client.post(CANCEL_PATH)

    assert response.status_code == 204
    assert orchestrator.megszakitasok == 1

def test_cancel_without_voice_side_not_error():
    client = build_client(orchestrator = None)

    assert client.post(CANCEL_PATH).status_code == 204

def test_failing_cancel_not_breaks_request():
    client = build_client(FakeOrchestrator(robban = True))

    assert client.post(CANCEL_PATH).status_code == 204

def test_orchestrator_exposes_cancel():
    assert callable(getattr(Orchestrator, "cancel_dictation", None))

class FakePipeline:
    def __init__(self) -> None:
        self.wake_word_paused = False

    def pause_wake_word(self, paused: bool) -> None:
        self.wake_word_paused = paused

def client_with_pipeline() -> TestClient:
    orchestrator = Orchestrator()
    orchestrator._voice_pipeline = FakePipeline()
    return build_client(orchestrator)

def test_open_panel_pauses_wake_word():
    client = client_with_pipeline()

    assert client.post(WAKE_WORD_PATH, json = {"paused": True}).status_code == 204
    assert client.get(STATUS_PATH).json()["wake_word_paused"] is True

def test_closing_panel_lifts_pause():
    client = client_with_pipeline()
    client.post(WAKE_WORD_PATH, json = {"paused": True})

    client.post(WAKE_WORD_PATH, json = {"paused": False})

    assert client.get(STATUS_PATH).json()["wake_word_paused"] is False

def test_without_voice_side_pause_not_error():
    client = build_client(Orchestrator())

    assert client.post(WAKE_WORD_PATH, json = {"paused": True}).status_code == 204
    assert client.get(STATUS_PATH).json()["wake_word_paused"] is False