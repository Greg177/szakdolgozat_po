import json

from one_ai.llm.client import OllamaError
from one_ai.llm.history import ConversationHistory
from one_ai.llm.recognizer import IntentRecognizer
from one_ai.llm.schema import INTENT_JSON_SCHEMA, IntentName
from tests.helpers import FakeOllamaClient

def build_response(intent: str, **params) -> dict:
    base = {"name": "", "query": "", "cmd": "", "response": ""}
    base.update(params)

    return {"intent": intent, "params": base}

def test_valid_answer_is_parsed():
    client = FakeOllamaClient([build_response("app_open", name = "spotify")])

    result = IntentRecognizer(client).recognize("nyisd meg a spotify-t")

    assert result.intent is IntentName.APP_OPEN
    assert result.params.name == "spotify"

def test_empty_text_never_reaches_the_model():
    client = FakeOllamaClient([])

    result = IntentRecognizer(client).recognize("   ")

    assert result.intent is IntentName.UNKNOWN
    assert client.calls == []

def test_ollama_failure_falls_back_to_unknown():
    client = FakeOllamaClient([OllamaError("timeout")])

    result = IntentRecognizer(client).recognize("nyisd meg a spotify-t")

    assert result.intent is IntentName.UNKNOWN

def test_schema_violation_falls_back_to_unknown():
    client = FakeOllamaClient([{"intent": "torold_a_lemezt", "params": {}}])

    result = IntentRecognizer(client).recognize("torold a lemezt")

    assert result.intent is IntentName.UNKNOWN

def test_extra_keys_from_the_model_are_ignored():
    answer = build_response("chat", response = "Negy.")
    answer["confidence"] = 0.9
    answer["params"]["extra"] = "valami"
    client = FakeOllamaClient([answer])

    result = IntentRecognizer(client).recognize("mennyi ketto meg ketto")

    assert result.intent is IntentName.CHAT
    assert result.params.response == "Negy."

def test_the_schema_is_sent_with_every_call():
    client = FakeOllamaClient([build_response("unknown")])

    IntentRecognizer(client).recognize("valami")

    _, schema, _ = client.calls[0]
    assert schema is INTENT_JSON_SCHEMA

def test_the_user_sentence_is_the_last_message():
    client = FakeOllamaClient([build_response("unknown")])

    IntentRecognizer(client).recognize("nyisd meg a spotify-t")

    messages, _, _ = client.calls[0]
    assert messages[0]["role"] == "system"
    assert messages[-1] == {"role": "user", "content": "nyisd meg a spotify-t"}

def test_without_a_history_the_prompt_is_exactly_two_messages():
    client = FakeOllamaClient([build_response("app_open", name = "spotify")])

    IntentRecognizer(client).recognize("nyisd meg a spotify-t")

    messages, _, _ = client.calls[0]
    assert [message["role"] for message in messages] == ["system", "user"]

def test_the_previous_turn_is_sent_with_the_next_question():
    client = FakeOllamaClient([
        build_response("file_search", query = "szakdolgozat"),
        build_response("app_open", name = "jegyzettomb"),
    ])
    recognizer = IntentRecognizer(client, history = ConversationHistory(max_turns = 3))

    recognizer.recognize("keresd meg a szakdolgozatot")
    recognizer.recognize("nyisd meg a jegyzettombot")

    messages, _, _ = client.calls[1]

    assert [message["role"] for message in messages] == ["system", "user", "assistant", "user"]
    assert messages[1]["content"] == "keresd meg a szakdolgozatot"
    assert messages[-1]["content"] == "nyisd meg a jegyzettombot"

def test_the_remembered_answer_is_schema_shaped_json():
    answer = build_response("chat", response = "Negy.")
    answer["confidence"] = 0.9
    client = FakeOllamaClient([answer, build_response("unknown")])
    recognizer = IntentRecognizer(client, history = ConversationHistory(max_turns = 3))

    recognizer.recognize("mennyi ketto meg ketto")
    recognizer.recognize("es harom meg harom")

    messages, _, _ = client.calls[1]
    remembered = json.loads(messages[2]["content"])

    assert messages[2]["role"] == "assistant"
    assert remembered == {
        "intent": "chat",
        "params": {"name": "", "query": "", "cmd": "", "response": "Negy.",
                   "topic": "", "format": "", "folder": "",
        },
    }

def test_failed_call_never_enters_the_history():
    client = FakeOllamaClient([OllamaError("timeout"), build_response("unknown")])
    recognizer = IntentRecognizer(client, history = ConversationHistory(max_turns = 3))

    recognizer.recognize("nyisd meg a spotify-t")

    assert len(recognizer.history) == 0

    recognizer.recognize("es most")

    messages, _, _ = client.calls[1]
    assert [message["role"] for message in messages] == ["system", "user"]

def test_schema_violation_never_enters_the_history():
    client = FakeOllamaClient([{"intent": "torold_a_lemezt", "params": {}}, build_response("unknown")])
    recognizer = IntentRecognizer(client, history = ConversationHistory(max_turns = 3))

    recognizer.recognize("torold a lemezt")
    assert len(recognizer.history) == 0

    recognizer.recognize("es most")

    messages, _, _ = client.calls[1]
    assert [message["role"] for message in messages] == ["system", "user"]