from app.models.app_settings import AppSettings
from app.repositories import settings_repository

class FakeDb:
    def __init__(self, row: AppSettings | None = None) -> None:
        self.row = row
        self.added: list[AppSettings] = []
        self.commits = 0

    def get(self, model, row_id):
        assert model is AppSettings
        assert row_id == 1
        return self.row

    def add(self, row: AppSettings) -> None:
        self.added.append(row)

    def commit(self) -> None:
        self.commits += 1

def test_stored_row_returned():
    row = AppSettings(id = 1, llm_model = "qwen3.5:9b")

    assert settings_repository.get_app_settings(FakeDb(row)) is row

def test_without_stored_row_nothing_selected():
    settings = settings_repository.get_app_settings(FakeDb())

    assert settings.id == 1
    assert settings.llm_model is None

def test_first_save_creates_one_row():
    db = FakeDb()

    settings_repository.save_llm_model(db, "qwen3.5:9b")

    assert len(db.added) == 1
    assert db.added[0].id == 1
    assert db.added[0].llm_model == "qwen3.5:9b"
    assert db.commits == 1

def test_later_save_updates_row():
    row = AppSettings(id = 1, llm_model = "gemma4-e4b:latest")
    db = FakeDb(row)

    settings_repository.save_llm_model(db, "qwen3.5:9b")

    assert row.llm_model == "qwen3.5:9b"
    assert db.commits == 1

def test_new_model_folder_clears_selected_model():
    row= AppSettings(id= 1, llm_model= "gemma4-e4b:latest")
    db = FakeDb(row)

    settings_repository.save_models_dir(db, "D:/ollama/models")

    assert row.models_dir == "D:/ollama/models"
    assert row.llm_model is None
    assert db.commits == 1