import threading
import time
import pytest

from one_ai.config import AiSettings
from one_ai.dialog import TEXT_NO_MODEL, DialogManager, Exchange, build_dialog_manager
from one_ai.executor.executor import (
    TEXT_CONFIRM_CANCELLED,
    TEXT_UNKNOWN,
    ExecutionResult,
    TaskExecutor,
)
from one_ai.llm.recognizer import IntentRecognizer
from one_ai.llm.client import OllamaError
from one_ai.llm.schema import IntentName, IntentParams, IntentResult
from one_ai.executor.whitelist import WHITELIST
from tests.helpers import FakeOllamaClient

WAKE_WORD = "hey_jarvis"

class FakeRecognizer:
    def __init__(self, results = None) -> None:
        self._results = list(results or [])
        self.client = FakeOllamaClient()
        self.texts: list[str] = []

    def recognize(self, text: str) -> IntentResult:
        self.texts.append(text)

        if not self._results:
            raise AssertionError("A FakeRecognizer tobb hivast kapott, mint amennyi valasz be lett allitva.")

        return self._results.pop(0)

class FakeExecutor:
    def __init__(self, confirmation: ExecutionResult | None = None) -> None:
        self._confirmation = confirmation
        self.confirmation_texts: list[str] = []
        self.executed: list[IntentResult] = []

    def consume_confirmation(self, text: str) -> ExecutionResult | None:
        self.confirmation_texts.append(text)
        return self._confirmation

    def execute(self, result: IntentResult) -> ExecutionResult:
        self.executed.append(result)
        return ExecutionResult(text = "kesz", ok = True, intent = result.intent)

class _NeverResolvingIndex:
    def __init__(self) -> None:
        self.build_calls = 0

    def build_async(self) -> None:
        self.build_calls += 1

    def wait_until_ready(self, timeout_sec: float) -> bool:
        return True

    def resolve(self, name: str) -> str | None:
        return None

def intent(intent_name: IntentName, **params) -> IntentResult:
    return IntentResult(intent = intent_name, params = IntentParams(**params))

def build_real_executor(now: list[float]):
    executed: list[str] = []

    executor = TaskExecutor(
        app_index = _NeverResolvingIndex(),
        search_roots = [],
        search = lambda *args, **kwargs:[],
        launch_app = lambda path: None,
        run_system_command = lambda command: executed.append(command.key),
        clock = lambda: now[0],
    )
    return executor, executed

def test_wake_word_is_stripped_before_recognition():
    recognizer = FakeRecognizer([intent(IntentName.APP_OPEN, name = "spotify")])
    executor = FakeExecutor()
    dialog = DialogManager(recognizer, executor, wake_word = WAKE_WORD)

    dialog.handle("Jarvis, nyisd meg a spotify-t")

    assert recognizer.texts == ["nyisd meg a spotify-t"]

def test_disabled_stripping_passes_the_whole_sentence():
    recognizer = FakeRecognizer([intent(IntentName.CHAT, response = "Szia.")])
    dialog = DialogManager(
        recognizer, FakeExecutor(), wake_word = WAKE_WORD, strip_wake_word_enabled = False
    )

    dialog.handle("  Jarvis, szia  ")

    assert recognizer.texts == ["Jarvis, szia"]

def test_only_the_wake_word_yields_no_answer():
    recognizer = FakeRecognizer([])
    executor = FakeExecutor()
    dialog = DialogManager(recognizer, executor, wake_word = WAKE_WORD)

    assert dialog.handle("Jarvis") is None
    assert recognizer.texts == []
    assert executor.confirmation_texts == []

def test_empty_transcript_reaches_neither_the_model_nor_the_executor():
    recognizer = FakeRecognizer([])
    executor = FakeExecutor()
    dialog = DialogManager(recognizer, executor, wake_word = WAKE_WORD)

    assert dialog.handle("   ") is None
    assert recognizer.texts == []
    assert executor.confirmation_texts == []

def test_pending_confirmation_short_circuits_the_model():
    answer = ExecutionResult(text = "Leallitom a gepet.", ok = True, intent = IntentName.SYSTEM_COMMAND)
    recognizer = FakeRecognizer([])
    executor = FakeExecutor(confirmation = answer)
    dialog = DialogManager(recognizer, executor, wake_word = WAKE_WORD)

    exchange = dialog.handle("Jarvis, igen")

    assert exchange.result is answer
    assert exchange.request == "igen"
    assert executor.confirmation_texts == ["igen"]
    assert recognizer.texts == []
    assert executor.executed == []

def test_without_pending_confirmation_the_model_decides():
    recognizer = FakeRecognizer([intent(IntentName.APP_OPEN, name = "spotify")])
    executor = FakeExecutor(confirmation = None)
    dialog = DialogManager(recognizer, executor, wake_word = WAKE_WORD)

    exchange = dialog.handle("Jarvis, nyisd meg a spotify-t")

    assert executor.confirmation_texts == ["nyisd meg a spotify-t"]
    assert len(executor.executed) == 1
    assert exchange.result.intent is IntentName.APP_OPEN
    assert exchange.request == "nyisd meg a spotify-t"

def test_real_chain_answers_a_chat_question():
    client = FakeOllamaClient([
        {"intent": "chat", "params": {"name": "", "query": "", "cmd": "", "response": "Negy."}}
    ])
    now = [0.0]
    executor, executed = build_real_executor(now)
    dialog = DialogManager(IntentRecognizer(client), executor, wake_word = WAKE_WORD)

    exchange = dialog.handle("Jarvis, mennyi ketto meg ketto")

    assert exchange.result.text == "Negy."
    assert exchange.result.ok is True
    assert exchange.result.intent is IntentName.CHAT
    assert exchange.request == "mennyi ketto meg ketto"
    assert client.calls[0][0][1]["content"] == "mennyi ketto meg ketto"
    assert executed == []

def test_real_chain_confirms_then_runs_the_destructive_command():
    client = FakeOllamaClient([
        {"intent": "system_command", "params": {"name": "", "query": "", "cmd": "shutdown", "response": ""}}
    ])
    now = [0.0]
    executor, executed = build_real_executor(now)
    dialog = DialogManager(IntentRecognizer(client), executor, wake_word = WAKE_WORD)

    question = dialog.handle("Jarvis, allitsd le a gepet").result

    assert question.text == WHITELIST["shutdown"].confirm_question
    assert question.ok is False
    assert executed == []
    assert executor.pending_command == "shutdown"

    now[0] = 5.0
    done = dialog.handle("Jarvis, igen").result

    assert done.text == WHITELIST["shutdown"].done_text
    assert done.ok is True
    assert executed == ["shutdown"]
    assert executor.pending_command is None

def test_awaiting_confirmation_is_true_only_while_a_command_is_pending():
    client = FakeOllamaClient([
        {"intent": "system_command", "params": {"name": "", "query": "", "cmd": "shutdown", "response": ""}}
    ])
    now = [0.0]
    executor, _ = build_real_executor(now)
    dialog = DialogManager(IntentRecognizer(client), executor, wake_word = WAKE_WORD)

    assert dialog.awaiting_confirmation is False

    dialog.handle("Jarvis, allitsd le a gepet")
    assert dialog.awaiting_confirmation is True

    now[0] = 5.0
    dialog.handle("igen")
    assert dialog.awaiting_confirmation is False

def test_real_chain_cancels_the_destructive_command():
    client = FakeOllamaClient([
        {"intent": "system_command", "params": {"name": "", "query": "", "cmd": "restart", "response": ""}}
    ])
    now = [0.0]
    executor, executed = build_real_executor(now)
    dialog = DialogManager(IntentRecognizer(client), executor, wake_word = WAKE_WORD)

    dialog.handle("Jarvis, inditsd ujra a gepet")
    now[0] = 3.0
    result = dialog.handle("Jarvis, megse").result

    assert result.text == TEXT_CONFIRM_CANCELLED
    assert result.ok is False
    assert executed == []

def test_real_chain_lets_the_confirmation_expire_and_asks_the_model_again():
    client = FakeOllamaClient([
        {"intent": "system_command", "params": {"name": "", "query": "", "cmd": "shutdown", "response": ""}},
        {"intent": "chat", "params": {"name": "", "query": "", "cmd": "", "response": "Rendben."}},
    ])
    now = [0.0]
    executor, executed = build_real_executor(now)
    dialog = DialogManager(IntentRecognizer(client), executor, wake_word = WAKE_WORD)

    dialog.handle("Jarvis, allitsd le a gepet").result
    now[0] = 31.0
    result = dialog.handle("Jarvis, igen").result

    assert executed == []
    assert result.text == "Rendben."
    assert len(client.calls) == 2

def test_real_chain_turns_an_unreadable_answer_into_the_unknown_text():
    client = FakeOllamaClient([{"intent": "torold_a_lemezt", "params": {}}])
    now = [0.0]
    executor, _ = build_real_executor(now)
    dialog = DialogManager(IntentRecognizer(client), executor, wake_word = WAKE_WORD)

    result = dialog.handle("Jarvis, torold a lemezt").result

    assert result.text == TEXT_UNKNOWN
    assert result.ok is False
    assert result.intent is IntentName.UNKNOWN

class ClosingClient(FakeOllamaClient):
    def __init__(self) -> None:
        super().__init__([])
        self.closed = False

    def close(self) -> None:
        self.closed = True

def test_close_reaches_the_ollama_client():
    client = ClosingClient()
    dialog = DialogManager(IntentRecognizer(client), FakeExecutor())

    dialog.close()

    assert client.closed is True

def test_close_survives_a_recognizer_without_close():
    DialogManager(FakeRecognizer([]), FakeExecutor()).close()

def test_disabled_llm_builds_no_dialog_manager():
    assert build_dialog_manager(AiSettings(llm_enabled = False)) is None

def test_build_dialog_manager_wires_the_wake_word_and_starts_the_index():
    index = _NeverResolvingIndex()
    settings = AiSettings(
        llm_enabled = True,
        wake_word_model = "hey_jarvis",
        strip_wake_word = True,
        llm_base_url = "http://127.0.0.1:1",
    )

    dialog = build_dialog_manager(settings, app_index = index, llm_model= "gemma4-e4b:latest")

    assert isinstance(dialog, DialogManager)
    assert index.build_calls == 1
    assert dialog.handle("Jarvis") is None
    assert dialog.handle("Jarvis, mennyi ketto meg ketto").result.text == TEXT_UNKNOWN

def test__build_dialog_manager_wires_documentum_writer():
    settings= AiSettings(llm_enabled= True, llm_base_url= "http://127.0.0.1:1")
    dialog= build_dialog_manager(settings, app_index= _NeverResolvingIndex(), llm_model= "gemma4-e4b:latest")

    with pytest.raises(OllamaError):
        dialog._executor._write_text("bevasarlolista: tej, kenyer")

def test_build_dialog_manager_use_saved_model():
    settings = AiSettings(llm_enabled= True, llm_model= "gemma4-e4b:latest", llm_base_url= "http://127.0.0.1:1")

    saved = build_dialog_manager(settings, app_index= _NeverResolvingIndex(), llm_model= "qwen3.5:9b")
    fresh = build_dialog_manager(settings, app_index= _NeverResolvingIndex())

    assert saved.llm_client.model == "qwen3.5:9b"
    assert fresh.llm_client.model == ""

def test_without_selected_model_question_not_reach_model():
    recognizer, executor = FakeRecognizer([]), FakeExecutor()
    recognizer.client.model = ""
    dialog = DialogManager(recognizer, executor, wake_word= WAKE_WORD)

    exchange = dialog.handle("Nyisd meg a jegyzettombot")

    assert exchange.result.text == TEXT_NO_MODEL
    assert exchange.result.ok is False
    assert recognizer.texts == []
    assert executor.executed == []

class SlowRecorgnizer:
    def __init__(self, delay_sec: float) -> None:
        self._delay_sec = delay_sec
        self.events: list[str] = []
        self.client = FakeOllamaClient()

    def recognize(self, text: str) -> IntentResult:
        self.events.append(f"be:{text}")
        time.sleep(self._delay_sec)
        self.events.append(f"ki:{text}")
        return intent(IntentName.CHAT, response = "Rendben.")

def test_two_inputs_do_not_interleave_in_the_chain():
    recognizer = SlowRecorgnizer(delay_sec = 0.05)
    dialog = DialogManager(recognizer, FakeExecutor(), wake_word = WAKE_WORD)

    threads = [
        threading.Thread(target = dialog.handle, args = ("hang parancs",)),
        threading.Thread(target = dialog.handle, args = ("gepelt parancs",)),
    ]

    for thread in threads:
        thread.start()

    for thread in threads:
        thread.join()

    assert len(recognizer.events) == 4
    assert recognizer.events[0].startswith("be:")
    assert recognizer.events[1] == recognizer.events[0].replace("be:", "ki:")
    assert recognizer.events[2].startswith("be:")
    assert recognizer.events[3] == recognizer.events[2].replace("be:", "ki:")

def test_a_typed_answer_can_confirm_a_command_asked_by_voice():
    client = FakeOllamaClient([
        {"intent": "system_command", "params": {"name": "", "query": "", "cmd": "shutdown", "response": ""}}
    ])
    now = [0.0]
    executor, executed = build_real_executor(now)
    dialog = DialogManager(IntentRecognizer(client), executor, wake_word = WAKE_WORD)

    dialog.handle("Jarvis, allitsd le a gepet")
    assert dialog.awaiting_confirmation is True

    now[0] = 4.0
    done = dialog.handle("igen").result

    assert done.text == WHITELIST["shutdown"].done_text
    assert executed == ["shutdown"]