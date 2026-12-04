from pathlib import Path

import pytest

from one_ai.executor.executor import (
    TEXT_APP_MISSING_NAME,
    TEXT_DOCUMENTUM_FAILED,
    TEXT_SEARCH_MISSING_QUERY,
    TEXT_UNKNOWN,
    ExecutionResult,
    TaskExecutor,
    TEXT_CONFIRM_CANCELLED,
    TEXT_SYSTEM_FAILED,
    TEXT_SYSTEM_NOT_ALLOWED,
)
from one_ai.executor.files import FileHit
from one_ai.llm.schema import IntentName, IntentParams, IntentResult
from one_ai.executor.whitelist import SystemCommandError
from one_ai.llm.client import OllamaError

class FakeAppIndex:
    def __init__(self, entries: dict[str, str] | None = None, ready: bool = True) -> None:
        self._entries = entries or {}
        self._ready = ready
        self.waited = False

    def wait_until_ready(self, timeout_sec: float) -> bool:
        self.waited = True
        return self._ready

    def resolve(self, name: str) -> str | None:
        return self._entries.get(name.lower())

def build_executor(entries = None, hits = None, launch_error = None, ready = True, clock = None, write_text= None, folder= Path("C\\nincs")):
    launched: list[str] = []
    executed: list[str] = []

    def fake_launch(path: str) -> None:
        if launch_error is not None:
            raise launch_error
        launched.append(path)

    def fake_search(query, roots, **kwargs):
        return list(hits or [])

    def fake_run(command) -> None:
        executed.append(command.key)

    executor = TaskExecutor(
        app_index = FakeAppIndex(entries, ready = ready),
        search_roots = ["C:\\nincs"],
        search = fake_search,
        launch_app = fake_launch,
        run_system_command = fake_run,
        write_text= write_text,
        document_folder= lambda key: folder,
        clock = clock if clock is not None else (lambda: 0.0),
    )
    executor.launched = launched
    executor.executed = executed
    return executor, launched

def intent(intent_name: IntentName, **params) -> IntentResult:
    return IntentResult(intent = intent_name, params = IntentParams(**params))

def hit(name: str, is_dir: bool = False) -> FileHit:
    return FileHit(path = Path("C:\\proba") / name, is_dir = is_dir)

def test_app_open_launches_the_resolved_path():
    executor, launched = build_executor({"spotify": "C:\\proba\\Spotify.lnk"})

    result = executor.execute(intent(IntentName.APP_OPEN, name = "Spotify"))

    assert result.ok is True
    assert launched == ["C:\\proba\\Spotify.lnk"]
    assert "Spotify" in result.text

def test_app_open_without_a_name_does_not_launch():
    executor, launched = build_executor({"spotify": "C:\\proba\\Spotify.lnk"})

    result = executor.execute(intent(IntentName.APP_OPEN, name = "  "))

    assert result == ExecutionResult(TEXT_APP_MISSING_NAME, False, IntentName.APP_OPEN)
    assert launched == []

def test_unknown_app_reports_a_miss():
    executor, launched = build_executor({})

    result = executor.execute(intent(IntentName.APP_OPEN, name = "nincs ilyen"))

    assert result.ok is False
    assert "nincs ilyen" in result.text
    assert launched == []

def test_launch_error_is_reported_not_raised():
    executor, _ = build_executor({"spotify": "C:\\proba\\Spotify.lnk"}, launch_error = OSError("nem indul"))

    result = executor.execute(intent(IntentName.APP_OPEN, name = "spotify"))

    assert result.ok is False

def test_app_open_waits_for_the_index():
    executor, _ = build_executor({"spotify": "C:\\proba\\Spotify.lnk"})

    executor.execute(intent(IntentName.APP_OPEN, name = "spotify"))

    assert executor._app_index.waited is True

def test_file_search_lists_the_first_three_names():
    executor, _ = build_executor(hits = [hit("a.docx"), hit("b.docx"), hit("c.docx"), hit("d.docx")])

    result = executor.execute(intent(IntentName.FILE_SEARCH, query = "docx"))

    assert result.ok is True
    assert result.text.startswith("4 találat")
    assert "d.docx" not in result.text

def test_file_search_with_one_hit_uses_the_singular_text():
    executor, _ = build_executor(hits = [hit("szakdolgozat.docx")])

    result = executor.execute(intent(IntentName.FILE_SEARCH, query = "szakdolgozat"))

    assert result.text == "Egy találat: szakdolgozat.docx."

def test_file_search_without_hits_is_not_an_error_but_not_ok():
    executor, _ = build_executor(hits = [])

    result = executor.execute(intent(IntentName.FILE_SEARCH, query = "nincs"))

    assert result.ok is False
    assert "nincs" in result.text

def test_file_search_without_a_query():
    executor, _ = build_executor()

    result = executor.execute(intent(IntentName.FILE_SEARCH, query = ""))

    assert result.text == TEXT_SEARCH_MISSING_QUERY

def test_chat_returns_the_model_answer():
    executor, _ = build_executor()

    result = executor.execute(intent(IntentName.CHAT, response = "Négy."))

    assert result == ExecutionResult("Négy.", True, IntentName.CHAT)

def test_chat_without_an_answer_falls_back():
    executor, _ = build_executor()

    result = executor.execute(intent(IntentName.CHAT, response = ""))

    assert result.ok is False

def test_unknown_intent_uses_the_documented_default():
    executor, _ = build_executor()

    result = executor.execute(intent(IntentName.UNKNOWN))

    assert result == ExecutionResult(TEXT_UNKNOWN, False, IntentName.UNKNOWN)

def test_file_search_uses_the_real_search_function(tmp_path):
    (tmp_path / "szakdolgozat.docx").write_text("")
    executor = TaskExecutor(app_index = FakeAppIndex(), search_roots = [str(tmp_path)])

    result = executor.execute(intent(IntentName.FILE_SEARCH, query = "szakdolgozat"))

    assert result.ok is True
    assert "szakdolgozat.docx" in result.text

@pytest.mark.parametrize("name", list(IntentName))
def test_every_intent_has_a_branch(name):
    executor, _ = build_executor()

    result = executor.execute(intent(name))

    assert isinstance(result, ExecutionResult)
    assert result.text

def test_harmless_command_runs_immediately():
    executor, _ = build_executor()

    result = executor.execute(intent(IntentName.SYSTEM_COMMAND, cmd = "lock"))

    assert result.ok is True
    assert executor.executed == ["lock"]

def test_command_outside_the_whitelist_never_runs():
    executor, _ = build_executor()

    result = executor.execute(intent(IntentName.SYSTEM_COMMAND, cmd = "format_c"))

    assert result.ok is False
    assert executor.executed == []
    assert "format_c" in result.text

def test_destructive_command_only_asks():
    executor, _ = build_executor()

    result = executor.execute(intent(IntentName.SYSTEM_COMMAND, cmd = "shutdown"))

    assert result.ok is False
    assert result.text.endswith("?")
    assert executor.executed == []
    assert executor.pending_command == "shutdown"

def test_confirmation_runs_the_pending_command():
    executor, _ = build_executor()
    executor.execute(intent(IntentName.SYSTEM_COMMAND, cmd = "shutdown"))

    result = executor.consume_confirmation("nem, hagyd")

    assert result is not None
    assert result.ok is False
    assert executor.executed == []
    assert executor.pending_command is None

def test_cancellation_drops_the_pending_command():
    executor, _ = build_executor()
    executor.execute(intent(IntentName.SYSTEM_COMMAND, cmd = "restart"))

    result = executor.consume_confirmation("nem, hagyd")

    assert result is not None
    assert result.ok is False
    assert executor.executed == []
    assert executor.pending_command is None

def test_cancellation_wins_over_confirmation_in_one_sentence():
    executor, _ = build_executor()
    executor.execute(intent(IntentName.SYSTEM_COMMAND, cmd = "shutdown"))

    executor.consume_confirmation("nem, megis rendben, hagyd")

    assert executor.executed == []

def test_unreletad_sentence_is_not_an_answer():
    executor, _ = build_executor()
    executor.execute(intent(IntentName.SYSTEM_COMMAND, cmd = "shutdown"))

    assert executor.consume_confirmation("nyisd meg a spotify-t") is None
    assert executor.pending_command == "shutdown"

def test_confirmation_expires():
    now = [0.0]
    executor, _ = build_executor(clock = lambda: now[0])
    executor.execute(intent(IntentName.SYSTEM_COMMAND, cmd = "shutdown"))

    now[0] = 999.0

    assert executor.consume_confirmation("igen") is None
    assert executor.executed == []
    assert executor.pending_command is None

def test_a_new_command_drops_the_pending_confirmation():
    executor, _ = build_executor()
    executor.execute(intent(IntentName.SYSTEM_COMMAND, cmd = "shutdown"))

    executor.execute(intent(IntentName.CHAT, response = "Szia."))

    assert executor.pending_command is None
    assert executor.consume_confirmation("igen") is None
    assert executor.executed == []

def test_confirmation_without_a_pending_command_is_none():
    executor, _ = build_executor()

    assert executor.consume_confirmation("igen") is None

def test_failed_command_is_reported_not_raised():
    def failing_run(command):
        raise SystemCommandError("nem sikerult")

    executor = TaskExecutor(
        app_index = FakeAppIndex(),
        search_roots = [],
        run_system_command = failing_run,
    )

    result = executor.execute(intent(IntentName.SYSTEM_COMMAND, cmd = "lock"))

    assert result.ok is False
    assert result.text == TEXT_SYSTEM_FAILED

def test_accented_confirmation_is_understood():
    executor, _ = build_executor()
    executor.execute(intent(IntentName.SYSTEM_COMMAND, cmd = "sleep"))

    result = executor.consume_confirmation("Igen, megerositem.")

    assert result is not None
    assert executor.executed == ["sleep"]

def document(**params) -> IntentResult:
    params.setdefault("name", "bevasarlolista")
    params.setdefault("topic", "bevasarlolista: tej, kenyer")
    params.setdefault("format", "txt")
    return intent(IntentName.DOCUMENT_CREATE, **params)

def test_document_create_only_asks(tmp_path):
    written: list[str]= []
    executor, _ = build_executor(write_text= written.append, folder= tmp_path)

    result= executor.execute(document())

    assert result.ok is False
    assert result.text == "Létrehozzam a(z) bevasarlolista.txt nevű fájlt az Asztalon?"
    assert executor.pending_command == "document_create"
    assert written == []
    assert list(tmp_path.iterdir()) == []

def test_confirmed_document_written_and_opened(tmp_path):
    executor, launched = build_executor(write_text= lambda topic: "tej\nkenyer", folder= tmp_path)
    executor.execute(document(folder= "downloads"))

    result= executor.consume_confirmation("igen")

    saved= tmp_path / "bevasarlolista.txt"

    assert result.ok is True
    assert result.text == "A kért fájl bevasarlolista.txt elkészült, a Letöltések mappában találja meg."
    assert saved.read_text(encoding= "utf-8") == "tej\nkenyer"
    assert launched == [str(saved)]
    assert executor.pending_command is None

def test_models_question_passed_without_waiting(tmp_path):
    executor, _ = build_executor(write_text= lambda topic: "x", folder= tmp_path)

    result= executor.execute(document(topic= "", response= "Miről szóljon a dokumentum?"))

    assert result.text == "Miről szóljon a dokumentum?"
    assert executor.pending_command is None

def test_failed_writing_reported_nothing_saved(tmp_path):
    def failing_write(topic):
        raise OllamaError("nincs modell")

    executor, launched = build_executor(write_text= failing_write, folder= tmp_path)
    executor.execute(document())

    result= executor.consume_confirmation("igen")

    assert result.ok is False
    assert result.text == TEXT_DOCUMENTUM_FAILED
    assert list(tmp_path.iterdir()) == []
    assert launched == []