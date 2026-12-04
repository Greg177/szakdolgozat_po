import logging
import threading

from dataclasses import dataclass

from one_ai.config import AiSettings, get_ai_settings
from one_ai.executor.app_index import AppIndex
from one_ai.executor.executor import ExecutionResult, TaskExecutor
from one_ai.executor.documents import write_document_text
from one_ai.executor.files import default_search_roots
from one_ai.llm.client import OllamaClient
from one_ai.llm.history import ConversationHistory
from one_ai.llm.recognizer import IntentRecognizer
from one_ai.llm.schema import IntentName
from one_ai.text import strip_wake_word

logger = logging.getLogger(__name__)

TEXT_NO_MODEL = "Még nincs kiválasztott nyelvi modell. A panelen lehet kiválasztani."

@dataclass(frozen = True)
class Exchange:
    request: str
    result: ExecutionResult

class DialogManager:
    def __init__(
            self,
            recognizer,
            executor,
            wake_word: str = "",
            strip_wake_word_enabled: bool = True,
    ) -> None:
        self._recognizer = recognizer
        self._executor = executor
        self._wake_word = wake_word
        self._strip_wake_word_enabled = strip_wake_word_enabled
        self._lock = threading.Lock()

    @property
    def awaiting_confirmation(self) -> bool:
        return self._executor.pending_command is not None

    @property
    def llm_client(self):
        return self._recognizer.client

    def handle(self, text: str) -> Exchange | None:
        with self._lock:
            return self._handle(text)

    def _handle(self, text: str) -> Exchange | None:
        cleaned = self._clean(text)

        if not cleaned:
            logger.info("A kerdes a szures utan uresen maradt -> nincs valasz.")
            return None

        confirmation = self._executor.consume_confirmation(cleaned)

        if confirmation is not None:
            return Exchange(request = cleaned, result = confirmation)

        if not self.llm_client.model:
            logger.warning("Nincs kivalasztott nyelvi modell -> a kerdes nem jut el a modellig.")
            no_model = ExecutionResult(text= TEXT_NO_MODEL, ok= False, intent= IntentName.UNKNOWN)
            return Exchange(request= cleaned, result= no_model)

        result = self._executor.execute(self._recognizer.recognize(cleaned))
        return Exchange(request = cleaned, result = result)

    def close(self) -> None:
        close = getattr(self._recognizer, "close", None)

        if callable(close):
            close()

    def _clean(self, text: str) -> str:
        if not self._strip_wake_word_enabled or not self._wake_word:
            return text.strip()

        cleaned = strip_wake_word(text, self._wake_word)

        if cleaned != text.strip():
            logger.info("Ebresztoszo levagva: '%s' -> '%s'", text.strip(), cleaned)

        return cleaned

def build_dialog_manager(
        settings: AiSettings | None = None,
        app_index: AppIndex | None = None,
        llm_model: str | None = None,
        llm_base_url: str | None = None,
) -> DialogManager | None:
    settings = settings if settings is not None else get_ai_settings()

    if not settings.llm_enabled:
        logger.info("A szandekfelismeres ki van kapcsolva (ONE_AI_LLM_ENABLED = false).")
        return None

    client = OllamaClient(
        base_url = llm_base_url or settings.llm_base_url,
        model = llm_model or "",
        keep_alive = settings.llm_keep_alive,
        temperature = settings.llm_temperature,
        num_predict = settings.llm_num_predict,
        disable_thinking = settings.llm_disable_thinking,
        timeout_sec = settings.llm_timeout_sec,
    )

    if not client.is_available():
        logger.warning(
            "Az Ollama (%s) most nem valaszol -> a lanc felall, de amig el nem indul, "
            "minden kerdesre 'Ezt nem ertettem' lesz a valasz.", settings.llm_base_url
        )

    index = app_index if app_index is not None else AppIndex()
    index.build_async()

    executor = TaskExecutor(
        app_index = index,
        search_roots = default_search_roots(settings.file_search_extra_roots),
        max_results = settings.file_search_max_results,
        search_timeout_sec = settings.file_search_timeout_sec,
        max_depth = settings.file_search_max_depth,
        confirm_timeout_sec = settings.system_command_confirm_sec,
        write_text= lambda topic: write_document_text(client, topic),
    )

    history = ConversationHistory(
        max_turns = settings.llm_history_turns,
        ttl_sec = settings.llm_history_ttl_sec,
    )

    return DialogManager(
        recognizer = IntentRecognizer(client, history = history),
        executor = executor,
        wake_word = settings.wake_word_model,
        strip_wake_word_enabled = settings.strip_wake_word,
    )