from app.core import ollama_server
from app.core.ollama_server import OllamaServer, is_ollama_models_dir

def test_ollama_models_folder_accapted(tmp_path):
    (tmp_path / "manifests").mkdir()
    (tmp_path / "blobs").mkdir()

    assert is_ollama_models_dir(str(tmp_path)) is True

def test_folder_document_rejected(tmp_path):
    (tmp_path / "dokument.docx").write_text("docx")
    (tmp_path / "jegyzet.txt").write_text("txt")

    assert is_ollama_models_dir(str(tmp_path)) is False

def test_folder_with_only_manifest_rejected(tmp_path):
    (tmp_path / "manifests").mkdir()

    assert is_ollama_models_dir(str(tmp_path)) is False

def test_folder_only_blobs_rejected(tmp_path):
    (tmp_path / "blobs").mkdir()

    assert is_ollama_models_dir(str(tmp_path)) is False


class FakeProcess:
    pid = 4241

    def wait(self, timeout):
        return 0

def test_stop_kills_whole_process_tree(monkeypatch):
    calls = []
    monkeypatch.setattr(ollama_server, "IS_WINDOWS", True)
    monkeypatch.setattr(ollama_server.subprocess, "run", lambda args, **kwargs: calls.append(args))
    server= OllamaServer()
    server._process= FakeProcess()

    server.stop()

    assert calls == [["taskkill", "/T", "/F", "/PID", "4241"]]
    assert server._process is None