from dataclasses import dataclass

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.error_handlers import register_error_handlers
from app.db.session import get_db
from app.routers import models

MODELS_PATH= "/api/models"
SELECT_PATH= "/api/models/current"
FOLDER_PATH= "/api/models/folder"
GB = 1_000_000_000

@dataclass
class FakeModel:
    name: str
    size_bytes: int

SMALL= FakeModel("gemma4-e4b:latest", 5 * GB)
LARGE= FakeModel("qwen3.5:9b", 7 * GB)

class FakeOrchestrator:
    def __init__(self, installed= (SMALL, LARGE), current= SMALL.name, robban: bool= False) -> None:
        self._installed = list(installed)
        self._current = current
        self._robban = robban
        self.selected: list[str] = []
        self.models_dirs: list[str] = []

    def installed_models(self):
        if self._robban:
            raise RuntimeError("Az Ollama nem valaszol")

        return self._installed

    def models_on_cpu(self):
        return {LARGE.name}

    def current_llm_model(self):
        return self._current

    def select_llm_model(self, name: str) -> None:
        self.selected.append(name)

    def current_models_dir(self):
        return "G:/models"

    def set_models_dir(self, models_dir: str) -> None:
        self.models_dirs.append(models_dir)

class FakeRepository:
    def __init__(self) -> None:
        self.saved: list[str] = []

    def save_llm_model(self, db, llm_model: str) -> None:
        self.saved.append(llm_model)

    def save_models_dir(self, db, models_dir: str) -> None:
        self.saved.append(models_dir)

def build_client(monkeypatch, orchestrator, repository: FakeRepository | None = None) -> TestClient:
    monkeypatch.setattr(models, "settings_repository", repository or FakeRepository())
    app = FastAPI()
    register_error_handlers(app)
    app.include_router(models.router)
    app.dependency_overrides[get_db] = lambda: object()

    if orchestrator is not None:
        app.state.orchestrator = orchestrator

    return TestClient(app)

def test_installed_models_listed_with_vram_mark(monkeypatch):
    client = build_client(monkeypatch, FakeOrchestrator())

    response = client.get(MODELS_PATH)

    assert response.status_code == 200
    assert response.json() == {
        "current": "gemma4-e4b:latest",
        "models_dir": "G:/models",
        "models": [
            {"name": "gemma4-e4b:latest", "size_bytes": 5 * GB, "fits_in_vram": True},
            {"name": "qwen3.5:9b", "size_bytes": 7 * GB, "fits_in_vram": False},
        ],
    }

def test_stopped_ollama_give_empty_list(monkeypatch):
    client = build_client(monkeypatch, FakeOrchestrator(robban= True))

    response = client.get(MODELS_PATH)

    assert response.status_code == 200
    assert response.json() == {"current": "gemma4-e4b:latest", "models_dir": "G:/models", "models": []}

def test_without_ai_side_nothing_listed(monkeypatch):
    client = build_client(monkeypatch, orchestrator = None)

    response = client.get(MODELS_PATH)

    assert response.status_code == 200
    assert response.json() == {"current": None, "models_dir": None, "models": []}

def test_selected_model_saved_and_applied(monkeypatch):
    orchestrator, repository = FakeOrchestrator(), FakeRepository()
    client = build_client(monkeypatch, orchestrator, repository)

    response = client.post(SELECT_PATH, json= {"name": "qwen3.5:9b"})

    assert response.status_code == 204
    assert repository.saved == ["qwen3.5:9b"]
    assert orchestrator.selected == ["qwen3.5:9b"]

def test_model_not_installed_rejected_nothing_changed(monkeypatch):
    orchestrator, repository = FakeOrchestrator(), FakeRepository()
    client = build_client(monkeypatch, orchestrator, repository)

    response = client.post(SELECT_PATH, json= {"name": "llama3:70b"})

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"
    assert repository.saved == []
    assert orchestrator.selected == []

def test_empty_name_rejected(monkeypatch):
    orchestrator, repository = FakeOrchestrator(), FakeRepository()
    client = build_client(monkeypatch, orchestrator, repository)

    response = client.post(SELECT_PATH, json= {"name": " "})

    assert response.status_code == 422
    assert repository.saved == []

def make_models_dir(root):
    (root / "manifests" / "registry.ollama.ai" / "library" / "qwen3").mkdir(parents= True)
    (root / "manifests" / "registry.ollama.ai" / "library" / "qwen3" / "4b").write_text("{}")
    (root / "blobs").mkdir()
    return root

def test_ollama_folder_saved_applied(monkeypatch, tmp_path):
    orchestrator, repository = FakeOrchestrator(), FakeRepository()
    client= build_client(monkeypatch, orchestrator, repository)
    folder= str(make_models_dir(tmp_path))

    response= client.post(FOLDER_PATH, json= {"path": folder})

    assert response.status_code == 204
    assert repository.saved == [folder]
    assert orchestrator.models_dirs == [folder]

def test_document_folder_rejected(monkeypatch, tmp_path):
    orchestrator, repository = FakeOrchestrator(), FakeRepository()
    client= build_client(monkeypatch, orchestrator, repository)
    (tmp_path / "dokument.docx").write_text("docx")
    (tmp_path / "jegyzet.txt").write_text("txt")

    response= client.post(FOLDER_PATH, json= {"path": str(tmp_path)})

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"
    assert repository.saved == []
    assert orchestrator.models_dirs == []