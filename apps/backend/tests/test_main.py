from sqlalchemy.exc import OperationalError

from app import main

def test_unreachable_database_falls_back_no_model(monkeypatch):
    def unreachable():
        raise OperationalError("SELECT 1", {}, Exception("connection refused"))

    monkeypatch.setattr(main, "SessionLocal", unreachable)

    saved = main.load_saved_llm_model()

    assert saved.llm_model is None
    assert saved.models_dir is None