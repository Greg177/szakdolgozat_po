from uuid import UUID, uuid4

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.error_handlers import register_error_handlers
from app.db.session import get_db
from app.routers import sessions

ACTIVE_PATH = "/api/sessions/active"

class FakeOrchestrator:
    def __init__(self, current_id: UUID | None = None, robban: bool = False) -> None:
        self._current_id = current_id
        self._robban = robban

    def current_session_id(self) -> UUID | None:
        if self._robban:
            raise RuntimeError("a hangoldal nem valaszol")
        return self._current_id

class FakeRepository:
    def get_session(self, db, session_id: UUID):
        return None

def build_client(orchestrator = "default") -> TestClient:
    app = FastAPI()
    register_error_handlers(app)
    app.include_router(sessions.router)
    app.dependency_overrides[get_db] = lambda: object()

    if orchestrator != "default":
        if orchestrator is not None:
            app.state.orchestrator = orchestrator
    else:
        app.state.orchestrator = FakeOrchestrator()

    return TestClient(app)

def test_the_running_conversation_is_returned():
    running_id = uuid4()
    client = build_client(FakeOrchestrator(current_id = running_id))

    response = client.get(ACTIVE_PATH)

    assert response.status_code == 200
    assert response.json()["session_id"] == str(running_id)

def test_without_a_running_conversation_the_answer_is_null():
    client = build_client(FakeOrchestrator(current_id = None))

    response = client.get(ACTIVE_PATH)

    assert response.status_code == 200
    assert response.json()["session_id"] is None

def test_without_the_voice_side_the_request_is_still_served():
    client = build_client(orchestrator = None)

    response = client.get(ACTIVE_PATH)

    assert response.status_code == 200
    assert response.json()["session_id"] is None

def test_a_failing_voice_side_does_not_break_the_request():
    client = build_client(FakeOrchestrator(robban = True))

    response = client.get(ACTIVE_PATH)

    assert response.status_code == 200
    assert response.json()["session_id"] is None

def test_the_active_path_is_not_read_as_a_session_id():
    client = build_client(FakeOrchestrator(current_id = None))

    assert client.get(ACTIVE_PATH).status_code == 200

def test_a_real_session_id_still_reaches_the_session_route(monkeypatch):
    monkeypatch.setattr(sessions, "session_repository", FakeRepository())
    client = build_client(FakeOrchestrator())

    response = client.get(f"/api/sessions/{uuid4()}")

    assert response.status_code == 404