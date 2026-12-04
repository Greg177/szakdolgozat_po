import json
import logging
import time

from pydantic import ValidationError

from one_ai.llm.client import OllamaError
from one_ai.llm.history import ConversationHistory
from one_ai.llm.prompt import build_messages
from one_ai.llm.schema import INTENT_JSON_SCHEMA, IntentResult, unknown_result

logger = logging.getLogger(__name__)

class IntentRecognizer:
    def __init__(
            self,
            client,
            json_schema: dict = INTENT_JSON_SCHEMA,
            history: ConversationHistory | None = None,
    ) -> None:
        self._client = client
        self._json_schema = json_schema
        self._history = history if history is not None else ConversationHistory(max_turns = 0)

    @property
    def history(self) -> ConversationHistory:
        return self._history

    @property
    def client(self):
        return self._client
    
    def close(self) -> None:
        close = getattr(self._client, "close", None)

        if callable(close):
            close()

    def recognize(self, text: str) -> IntentResult:
        cleaned = text.strip()

        if not cleaned:
            return unknown_result()

        started_at = time.monotonic()

        try:
            raw = self._client.chat_json(build_messages(cleaned, self._history.messages()), self._json_schema)
        except OllamaError as error:
            logger.error("A szandekfelismeres sikertelen: %s", error)
            return unknown_result()

        try:
            result = IntentResult.model_validate(raw)
        except ValidationError as error:
            logger.error("Az Ollama valasza nem felel meg a semanak: %s", error)
            return unknown_result()

        self._history.remember(cleaned, self._serialize(result))

        logger.info(
            "Szandek: %s (%.2f mp) %s",
            result.intent.value,
            time.monotonic() - started_at,
            result.params.model_dump(exclude_defaults = True),
        )
        return result

    @staticmethod
    def _serialize(result: IntentResult) -> str:
        return json.dumps(
            result.model_dump(mode = "json"),
            ensure_ascii = False,
            separators = (",", ":"),
        )