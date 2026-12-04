import json

import httpx
import pytest

from one_ai.llm.client import InstalledModel, OllamaClient, OllamaError
from one_ai.llm.schema import INTENT_JSON_SCHEMA

BASE_URL = "http://127.0.0.1:11434"

def build_client(handler, **kwargs):
    transport = httpx.MockTransport(handler)
    http_client = httpx.Client(base_url = BASE_URL, transport = transport)
    return OllamaClient(model = "qwen3:4b", http_client = http_client, **kwargs)

def chat_response(content: str) -> httpx.Response:
    return httpx.Response(200, json = {"message": {"role": "assistant", "content": content}})

def test_request_carries_the_schema_and_disables_streaming():
    captured = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured.update(json.loads(request.content))
        return chat_response('{"intent": "chat", "params": {"name": "", "query": "", "cmd": "", "response": ""}}')

    client = build_client(handler)
    client.chat_json([{"role": "user", "content": "szia"}], INTENT_JSON_SCHEMA)

    assert captured["format"] == INTENT_JSON_SCHEMA
    assert captured["stream"] is False
    assert captured["think"] is False
    assert captured["options"]["temperature"] == 0.0

def test_valid_json_content_is_parsed():
    client = build_client(lambda request: chat_response('{"intent": "app_open", "params": {"name": "spotify", "query": "", "cmd": "", "response": ""}}'))

    parsed = client.chat_json([], INTENT_JSON_SCHEMA)

    assert parsed["intent"] == "app_open"
    assert parsed["params"]["name"] == "spotify"

def test_empty_content_raises():
    client = build_client(lambda request: chat_response("   "))

    with pytest.raises(OllamaError, match = "ures valasz"):
        client.chat_json([], INTENT_JSON_SCHEMA)

def test_invalid_json_content_raises():
    client = build_client(lambda request: chat_response("nem json"))

    with pytest.raises(OllamaError, match = "nem ervenyes JSON"):
        client.chat_json([], INTENT_JSON_SCHEMA)

def test_http_error_is_wrapped():
    client = build_client(lambda request: httpx.Response(500, text = "belso hiba"))

    with pytest.raises(OllamaError, match = "sikertelen"):
        client.chat_json([], INTENT_JSON_SCHEMA)

def test_think_is_dropped_and_retried_on_400():
    payloads = []

    def handler(request: httpx.Request) -> httpx.Response:
        payload = json.loads(request.content)
        payloads.append(payload)

        if "think" in payload:
            return httpx.Response(400, json = {"error": "\"qwen3:4b\" does not support thinking"})

        return chat_response('{"intent": "unknown", "params": {"name": "", "query": "", "cmd": "", "response": ""}}')

    client = build_client(handler)
    parsed = client.chat_json([], INTENT_JSON_SCHEMA)

    assert len(payloads) == 2
    assert "think" not in payloads[1]
    assert parsed["intent"] == "unknown"

def test_is_available_is_false_when_ollama_is_down():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("connection refused", request = request)

    assert build_client(handler).is_available() is False

def test_available_models_lists_the_pulled_models():
    body = {"models": [{"name": "qwen3:4b", "size": 2_500_000_000}, {"name": "gemma4-e4b:latest", "size": 3_000_000_000}]}
    client = build_client(lambda request: httpx.Response(200, json= body))

    assert client.available_models() == [
        InstalledModel(name= "qwen3:4b", size_bytes= 2_500_000_000),
        InstalledModel(name= "gemma4-e4b:latest", size_bytes= 3_000_000_000),
    ]

def test_models_spill_to_cpu():
    body = {"models": [
        {"name": "gemma4-e4b:latest", "size": 3_014_000_000, "size_vram": 3_014_000_000},
        {"name": "qwen3.5:9b", "size": 5_379_000_000, "size_vram": 4_100_000_000},
    ]}

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path != "/api/ps":
            return httpx.Response(404)
        return httpx.Response(200, json= body)

    client= build_client(handler)

    assert client.models_on_cpu() == {"qwen3.5:9b"}

def test_failing_query_wrapped():
    client = build_client(lambda request: httpx.Response(500, text= "belso hiba"))

    with pytest.raises(OllamaError, match= "modellista"):
        client.models_on_cpu()

def test_changed_model_used_next_call():
    captured = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured.update(json.loads(request.content))
        return chat_response('{"intent": "unknown", "params": {"name": "", "query": "", "cmd": "", "response": ""}}')

    client = build_client(handler)
    client.model = "qwen3.5:9b"
    client.chat_json([], INTENT_JSON_SCHEMA)

    assert captured["model"] == "qwen3.5:9b"

def test_model_can_be_overridden_per_call():
    captured = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured.update(json.loads(request.content))
        return chat_response('{"intent": "unknown", "params": {"name": "", "query": "", "cmd": "", "response": ""}}')

    client = build_client(handler)
    client.chat_json([], INTENT_JSON_SCHEMA, model = "gemma4-12b:latest")

    assert captured["model"] == "gemma4-12b:latest"
    assert client.model == "qwen3:4b"

def test_think_is_not_sent_again_after_the_model_rejected_it():
    payloads = []

    def handler(request: httpx.Request) -> httpx.Response:
        payload = json.loads(request.content)
        payloads.append("think" in payload)

        if "think" in payload:
            return httpx.Response(400, json = {"error": "does not support thinking"})

        return chat_response('{"intent": "unknown", "params": {"name": "", "query": "", "cmd": "", "response": ""}}')

    client = build_client(handler)
    client.chat_json([], INTENT_JSON_SCHEMA)
    client.chat_json([], INTENT_JSON_SCHEMA)

    assert payloads == [True, False, False]

def test_num_predict_can_raised_per_call():
    captured = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured.update(json.loads(request.content))
        return chat_response('{"text": "szia"}')

    client= build_client(handler, num_predict= 256)
    client.chat_json([], {}, num_predict= 1024)

    assert captured["options"]["num_predict"] == 1024