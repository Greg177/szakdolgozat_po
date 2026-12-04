import logging
import threading

from typing import Any

from app.core.voice_session import VoiceSessionRecorder
from app.schemas.voice import VoiceState
from app.core.ollama_server import OLLAMA_URL, OllamaServer

logger = logging.getLogger(__name__)

class Orchestrator:
    def __init__(self, llm_model: str | None = None, models_dir: str | None = None) -> None:
        self._llm_model = llm_model
        self._models_dir = models_dir
        self._ollama_server = OllamaServer()
        self._state = VoiceState.IDLE
        self._state_lock = threading.Lock()
        self._running = False
        self._voice_pipeline: Any | None = None
        self._dialog: Any | None = None
        self._last_transcript: str | None = None
        self._last_response: str | None = None
        self._voice_sessions = VoiceSessionRecorder()

    def get_state(self) -> VoiceState:
        with self._state_lock:
            return self._state
        
    def set_state(self, new_state: VoiceState) -> None:
        with self._state_lock:
            self._state = new_state

    def get_last_transcript(self) -> str | None:
        with self._state_lock:
            return self._last_transcript

    def get_last_response(self) -> str | None:
        with self._state_lock:
            return self._last_response
    
    def start(self) -> None:
        if self._running:
            return
        
        self._running = True
        self._start_ollama_server()
        self._start_dialog()
        self._start_voice_pipeline()

    def stop(self) -> None:
        if not self._running:
            return
        
        self._running = False
        self._stop_voice_pipeline()
        self._stop_dialog()
        self._ollama_server.stop()
        self.set_state(VoiceState.IDLE)

    def _start_ollama_server(self) -> None:
        if self._models_dir is None:
            return

        try:
            self._ollama_server.start(self._models_dir)
        except OSError:
            logger.exception("A sajat Ollama szerver nem indithato --> a modellek nem erhetok el.")

    def _start_dialog(self) -> None:
        try:
            from one_ai.dialog import build_dialog_manager
        except ImportError as error:
            logger.warning(
                "Az AI modul nem importalhato (%s) -> sem a hangfigyeles, "
                "sem a gepelt chat nem tud valaszolni.", error
            )
            return

        try:
            self._dialog = build_dialog_manager(llm_model = self._llm_model, llm_base_url = OLLAMA_URL)
        except Exception:
            logger.exception(
                "A parbeszed-kezelo felepitese sikertelen -> a backend tovabb fut."
            )

    def _stop_dialog(self) -> None:
        if self._dialog is None:
            return

        try:
            self._dialog.close()
        except Exception:
            logger.exception("A parbeszed-kezelo lezarasa hibara futott.")
        finally:
            self._dialog = None

    def installed_models(self) -> list[Any]:
        if self._dialog is None:
            return []

        return self._dialog.llm_client.available_models()

    def models_on_cpu(self) -> set[str]:
        if self._dialog is None:
            return set()

        return self._dialog.llm_client.models_on_cpu()

    def current_models_dir(self) -> str | None:
        return self._models_dir

    def set_models_dir(self, models_dir: str) -> None:
        self._models_dir = models_dir
        self._ollama_server.start(models_dir)
        self.select_llm_model("")

    def current_llm_model(self) -> str | None:
        if self._dialog is None:
            return None

        return self._dialog.llm_client.model or None

    def select_llm_model(self, name: str) -> None:
        if self._dialog is None:
            return

        self._dialog.llm_client.model = name
        logger.info("A nyelvi modell atallitva: %s", name)

    def handle_text(self, text: str) -> Any | None:
        if self._dialog is None:
            logger.warning("Nincs parbeszed-kezelo -> a gepelt kerdesre a valasz elmarad.")
            return None

        try:
            return self._dialog.handle(text)
        except Exception:
            logger.exception("A gepelt kerdes feldolgozasa hibara futott.")
            return None

    def current_session_id(self) -> Any | None:
        return self._voice_sessions.current_session_id()

    def adopt_session(self, session_id: Any) -> None:
        self._voice_sessions.adopt(session_id)

    def dictate(self) -> str:
        if self._voice_pipeline is None:
            return ""

        return self._voice_pipeline.dictate() or ""

    def cancel_dictation(self) -> None:
        if self._voice_pipeline is None:
            return

        self._voice_pipeline.cancel_dictation()

    def pause_wake_word(self, paused: bool) -> None:
        if self._voice_pipeline is None:
            return

        self._voice_pipeline.pause_wake_word(paused)

    def wake_word_paused(self) -> bool:
        return self._voice_pipeline is not None and self._voice_pipeline.wake_word_paused

    def _start_voice_pipeline(self) -> None:
        try:
            from one_ai.pipeline import VoicePipeline
        except ImportError as error:
            logger.warning(
                "Az AI modul (one_ai) nem importalhato (%s) -> a hangfigyeles kimarad. "
                "Telepitsd: pip install -e apps/ai", error
            )
            return

        try:
            pipeline = VoicePipeline(
                on_transcription = self._on_transcription,
                on_state_change = self._on_voice_state_change,
                on_response = self._on_response,
                dialog = self._dialog,
            )
            pipeline.start()
        except Exception:
            logger.exception("A hangfeldolgozo pipeline inditasa sikertelen -> a backend tovabb fut.")
            return

        self._voice_pipeline = pipeline

    def _stop_voice_pipeline(self) -> None:
        if self._voice_pipeline is None:
            return

        try:
            self._voice_pipeline.stop()
        except Exception:
            logger.exception("A hangfeldolgozo pipeline leallitasa hibara futott.")
        finally:
            self._voice_pipeline = None

    def _on_voice_state_change(self, state: Any) -> None:
        try:
            self.set_state(VoiceState(state.value))
        except ValueError:
            logger.warning("Ismeretlen hangallapot erkezett: %s", state)

    def _on_transcription(self, transcription: Any) -> None:
        logger.info("Hangbol felismert szoveg: %s", transcription.text)
        with self._state_lock:
            self._last_transcript = transcription.text

    def _on_response(self, exchange: Any) -> None:
        result = exchange.result
        logger.info("Valasz a felhasznalonak (%s): %s", result.intent.value, result.text)
        with self._state_lock:
            self._last_response = result.text

        self._voice_sessions.record(exchange.request, result.text)