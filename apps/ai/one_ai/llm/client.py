import json
import logging
from dataclasses import dataclass
from typing import Any

import httpx

logger = logging.getLogger(__name__)

CHAT_ENDPOINT = "/api/chat"
TAGS_ENDPOINT = "/api/tags"
PS_ENDPOINT = "/api/ps"
AVAILABILITY_TIMEOUT_SEC = 2.0

class OllamaError(RuntimeError):
    pass

@dataclass(frozen= True)
class InstalledModel:
    name: str
    size_bytes: int

class OllamaClient:
    def __init__(
            self,
            base_url: str = "http://127.0.0.1:11434",
            model: str = "gemma4-e4b:latest",
            keep_alive: str = "30m",
            temperature: float = 0.0,
            num_predict: int = 256,
            disable_thinking: bool = True,
            http_client: httpx.Client | None = None,
            timeout_sec: float = 45.0,
    ) -> None:
        self._model = model
        self._keep_alive = keep_alive
        self._temperature = temperature
        self._num_predict = num_predict
        self._disable_thinking = disable_thinking
        self._client = http_client if http_client is not None else httpx.Client(
            base_url = base_url.rstrip("/"), timeout = timeout_sec
        )

    @property
    def model(self) -> str:
        return self._model

    @model.setter
    def model(self, name: str) -> None:
        self._model = name

    def is_available(self) -> bool:
        try:
            response = self._client.get(TAGS_ENDPOINT, timeout = AVAILABILITY_TIMEOUT_SEC)
            response.raise_for_status()
        except httpx.HTTPError as error:
            logger.warning("Az Ollama nem erheto el: %s", error)
            return False
        return True

    def available_models(self) -> list[InstalledModel]:
        return [
            InstalledModel(name= entry["name"], size_bytes= entry.get("size", 0))
            for entry in self._get_models(TAGS_ENDPOINT) if entry.get("name")
        ]

    def models_on_cpu(self) -> set[str]:
        return {
            entry["name"]
            for entry in self._get_models(PS_ENDPOINT)
            if entry.get("name") and entry.get("size_vram", 0) < entry.get("size", 0)
        }

    def _get_models(self, endpoint: str) -> list[dict[str, Any]]:
        try:
            response = self._client.get(endpoint)
            response.raise_for_status()
            return response.json().get("models", [])
        except (httpx.HTTPError, ValueError) as error:
            raise OllamaError(f"A modellista lekerdezese sikertelen: {error}") from error

    def chat_json(self, messages: list[dict[str, str]], json_schema: dict, model: str | None = None, num_predict: int | None = None) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "model": model or self._model,
            "messages": messages,
            "stream": False,
            "format": json_schema,
            "keep_alive": self._keep_alive,
            "options": {
                "temperature": self._temperature,
                "num_predict": num_predict or self._num_predict,
            },
        }
        if self._disable_thinking:
            payload["think"] = False

        data = self._post_chat(payload)
        content = (data.get("message", {}).get("content") or "").strip()

        if not content:
            raise OllamaError("Az Ollama ures valaszt adott.")

        try:
            parsed = json.loads(content)
        except json.JSONDecodeError as error:
            raise OllamaError(f"Az Ollama valasza nem ervenyes JSON: {content[:200]}") from error

        if not isinstance(parsed, dict):
            raise OllamaError(f"Az Ollama valasza nem JSON objektum: {content[:200]}")

        return parsed

    def close(self) -> None:
        self._client.close()

    def _post_chat(self, payload: dict[str, Any]) -> dict[str, Any]:
        try:
            response = self._client.post(CHAT_ENDPOINT, json = payload)

            if response.status_code == 400 and "think" in payload and "think" in response.text.lower():
                logger.warning(
                    "A(z) %s modell nem tamogatja a 'think' kapcsolot -> ujraprobalas nelkule.",
                    payload["model"],
                )
                self._disable_thinking = False
                retry_payload = {key: value for key, value in payload.items() if key != "think"}
                response = self._client.post(CHAT_ENDPOINT, json = retry_payload)

            response.raise_for_status()
            return response.json()
        except httpx.HTTPError as error:
            raise OllamaError(f"Az Ollama hivas sikertelen: {error}") from error
        except ValueError as error:
            raise OllamaError(f"Az Ollama valasza nem olvashato JSON-kent: {error}") from error