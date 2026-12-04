from uuid import UUID, uuid4

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.error_handlers import register_error_handlers
from app.db.session import get_db
from app.routers import chat

class FakeSession:
    def __init__(self, title: str, source: str) -> None:
        self.id: UUID = uuid4()
        self.title = title
        self.source = source

class FakeRepository:
    def __init__(self, missing: bool = False) -> None:
        self.sessions: dict[UUID, FakeSession] = {}
        self.messages: list[dict] = []
        self.touched: list[UUID] = []
        self._missing = missing

    def create_session(self, db, title: str, source: str) -> FakeSession:
        session = FakeSession(title = title, source = source)
        self.sessions[session.id] = session
        return session

    def get_session(self, db, session_id: UUID) -> FakeSession | None:
        if self._missing:
            return None
        return self.sessions.get(session_id)

    def touch_session(self, db, session) -> None:
        self.touched.append(session.id)

    def add_message(self, db, session_id: UUID, role: str, content: str, input_mode = None) -> None:
        self.messages.append({
            "session_id": session_id, "role": role,
            "content": content, "input_mode": input_mode,
        })

class FakeIntent:
    value = "chat"

class FakeResult:
    def __init__(self, text: str) -> None:
        self.text = text
        self.intent = FakeIntent()
        self.ok = True

class FakeExchange:
    def __init__(self, request: str, answer: str) -> None:
        self.request = request
        self.result = FakeResult(answer)

class FakeOrchestrator:
    def __init__(
            self, 
            answer: str | None = "Negy.",
        ) -> None:
        self._answer = answer
        self.texts: list[str] = []
        self.adopted: list[UUID] = []

    def handle_text(self, text: str):
        self.texts.append(text)
        return None if self._answer is None else FakeExchange(text, self._answer)

    def adopt_session(self, session_id: UUID) -> None:
        self.adopted.append(session_id)

def build_client(monkeypatch, repository: FakeRepository, orchestrator = "default") -> TestClient:
    monkeypatch.setattr(chat, "session_repository", repository)
    monkeypatch.setattr(chat, "message_repository", repository)

    app = FastAPI()
    register_error_handlers(app)
    app.include_router(chat.router)
    app.dependency_overrides[get_db] = lambda: object()

    if orchestrator != "default":
        if orchestrator is not None:
            app.state.orchestrator = orchestrator
    else:
        app.state.orchestrator = FakeOrchestrator()

    return TestClient(app)

def test_the_typed_message_reaches_the_intent_chain(monkeypatch):
    repository = FakeRepository()
    orchestrator = FakeOrchestrator(answer = "Negy.")
    client = build_client(monkeypatch, repository, orchestrator)

    response = client.post("/api/chat", json = {"message": "mennyi ketto meg ketto"})

    assert response.status_code == 200
    assert response.json()["reply"] == "Negy."
    assert orchestrator.texts == ["mennyi ketto meg ketto"]

def test_the_mock_echo_is_gone(monkeypatch):
    repository = FakeRepository()
    client = build_client(monkeypatch, repository, FakeOrchestrator(answer = "Rendben."))

    reply = client.post("/api/chat", json = {"message": "szia"}).json()["reply"]

    assert reply == "Rendben."
    assert not reply.startswith("Echo:")

def test_both_messages_are_saved_with_the_text_input_mode(monkeypatch):
    repository = FakeRepository()
    client = build_client(monkeypatch, repository)

    client.post("/api/chat", json = {"message": "szia"})

    assert len(repository.messages) == 2
    user, assistant = repository.messages

    assert user["role"] == "user"
    assert user["input_mode"] == "text"
    assert assistant["role"] == "assistant"
    assert assistant["input_mode"] == "text"
    assert user["session_id"] == assistant["session_id"]

def test_a_new_session_is_opened_with_the_text_source(monkeypatch):
    repository = FakeRepository()
    client = build_client(monkeypatch, repository)
    
    client.post("/api/chat", json = {"message": "nyisd meg a jegyzettombot"})

    session = next(iter(repository.sessions.values()))
    assert session.source == "text"
    assert session.title == "nyisd meg a jegyzettombot"
    assert len(repository.touched) == 1

def test_a_long_message_is_truncated_in_the_title(monkeypatch):
    repository = FakeRepository()
    client = build_client(monkeypatch, repository)
    hosszu = "keresd meg azt a fajlt aminek a neveben van a szakdolgozat szo valahol"

    client.post("/api/chat", json = {"message": hosszu})

    session = session = next(iter(repository.sessions.values()))
    assert session.title == hosszu[:chat.SESSION_TITLE_MAX_LENGTH]

def test_an_unknown_session_is_a_not_found(monkeypatch):
    repository = FakeRepository(missing = True)
    client = build_client(monkeypatch, repository)

    response = client.post("/api/chat", json = {"message": "szia", "session_id": str(uuid4())})

    assert response.status_code == 404

def test_a_missing_chain_still_answers_and_still_saves(monkeypatch):
    repository = FakeRepository()
    client = build_client(monkeypatch, repository, FakeOrchestrator(answer = None))

    reply = client.post("/api/chat", json = {"message": "szia"}).json()["reply"]

    assert reply == chat.TEXT_NO_ANSWER
    assert len(repository.messages) == 2

def test_a_missing_orchestrator_does_not_crash_the_endpoint(monkeypatch):
    repository = FakeRepository()
    client = build_client(monkeypatch, repository, orchestrator = None)

    response = client.post("/api/chat", json = {"message": "szia"})

    assert response.status_code == 200
    assert response.json()["reply"] == chat.TEXT_NO_ANSWER

def test_a_typed_message_never_join_the_running_conversation(monkeypatch):
    repository = FakeRepository()
    running = repository.create_session(None, title = "halkitsd le", source = "text")
    orchestrator = FakeOrchestrator()
    client = build_client(monkeypatch, repository, orchestrator)

    response = client.post("/api/chat", json = {"message": "es most hangositsd fel"})

    assert response.status_code == 200
    assert response.json()["session_id"] != str(running.id)
    assert len(repository.sessions) == 2
    assert all(message["session_id"] != running.id for message in repository.messages)

def test_a_typed_message_opens_a_new_chat_when_nothing_is_running(monkeypatch):
    repository = FakeRepository()
    orchestrator = FakeOrchestrator()
    client = build_client(monkeypatch, repository, orchestrator)

    response = client.post("/api/chat", json = {"message": "mennyi ketto meg ketto"})

    assert response.status_code == 200
    assert len(repository.sessions) == 1
    session = next(iter(repository.sessions.values()))
    assert session.source == "text"

def test_an_explicit_session_id_wins_over_the_running_conversation(monkeypatch):
    repository = FakeRepository()
    chosen = repository.create_session(None, title = "regi chat", source = "text")
    running = repository.create_session(None, title = "hangchat", source = "voice")
    orchestrator = FakeOrchestrator()
    client = build_client(monkeypatch, repository, orchestrator)

    response = client.post(
        "/api/chat", json = {"message": "ide irok", "session_id": str(chosen.id)}
    )

    assert response.json()["session_id"] == str(chosen.id)
    assert all(message["session_id"] == chosen.id for message in repository.messages)

def test_the_voice_side_is_told_which_conversation_we_are_in(monkeypatch):
    repository = FakeRepository()
    orchestrator = FakeOrchestrator()
    client = build_client(monkeypatch, repository, orchestrator)

    response = client.post("/api/chat", json = {"message": "mennyi ketto meg ketto"})

    session_id = next(iter(repository.sessions.values())).id
    assert orchestrator.adopted == [session_id]
    assert response.json()["session_id"] == str(session_id)

def test_the_chat_still_answers_without_an_orchestrator(monkeypatch):
    repository = FakeRepository()
    client = build_client(monkeypatch, repository, orchestrator = None)

    response = client.post("/api/chat", json = {"message": "mennyi ketto meg ketto"})

    assert response.status_code == 200
    assert len(repository.sessions) == 1
    assert len(repository.messages) == 2