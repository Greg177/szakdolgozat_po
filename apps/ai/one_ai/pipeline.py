import logging
import threading
import time

from collections.abc import Callable
from enum import Enum

from one_ai.audio.capture import MicrophoneStream
from one_ai.bootstrap import prepare_runtime
from one_ai.config import AiSettings, get_ai_settings
from one_ai.stt.recorder import UtteranceRecorder
from one_ai.stt.transcriber import Transcription, WhisperTranscriber
from one_ai.stt.vad import SilenceDetector
from one_ai.tts.speaker import PiperSpeaker, build_speaker
from one_ai.wakeword.detector import WakeWordDetector

from one_ai.dialog import DialogManager, Exchange, build_dialog_manager
from one_ai.executor.executor import ExecutionResult

logger = logging.getLogger(__name__)

RING_BUFFER_SEC = 10.0
FRAME_READ_TIMEOUT_SEC = 1.0
UNLOADER_INTERVAL_SEC = 30.0
DICTATION_TIMEOUT_SEC = 30.0

CONFIRM_PROMPT = "Igen. Nem. Mégse. Rendben."
WAKE_WORD_PAUSE_SEC = 60.0

class VoicePipelineState(str, Enum):
    IDLE = "idle"
    LISTENING = "listening"
    RECORDING = "recording"
    PROCESSING = "processing"
    SPEAKING = "speaking"

StateCallback = Callable[[VoicePipelineState], None]
TranscriptionCallback = Callable[[Transcription], None]
ResponseCallback = Callable[[Exchange], None]

class VoicePipeline:
    def __init__(
            self,
            settings: AiSettings | None = None,
            on_transcription: TranscriptionCallback | None = None,
            on_state_change: StateCallback | None = None,
            on_response: ResponseCallback | None = None,
            dialog: DialogManager | None = None,
    ) -> None:
        self._settings = settings if settings is not None else get_ai_settings()
        self._on_transcription = on_transcription
        self._on_state_change = on_state_change
        self._on_response = on_response

        self._stop_event = threading.Event()
        self._worker_thread: threading.Thread | None = None
        self._unloader_thread: threading.Thread | None = None

        self._microphone: MicrophoneStream | None = None
        self._transcriber: WhisperTranscriber | None = None
        self._dialog: DialogManager | None = dialog
        self._owns_dialog = dialog is None
        self._speaker: PiperSpeaker | None = None
        self._state = VoicePipelineState.IDLE
        self._dictation_requested = threading.Event()
        self._dictation_done = threading.Event()
        self._dictation_cancel = threading.Event()
        self._dictation_text = ""
        self._wake_word_paused_until = 0.0

    @property
    def state(self) -> VoicePipelineState:
        return self._state

    @property
    def is_running(self) -> bool:
        return self._worker_thread is not None and self._worker_thread.is_alive()

    def start(self) -> None:
        if self._worker_thread is not None:
            return

        if not self._settings.voice_enabled:
            logger.info("A hangfigyeles ki van kapcsolva (ONE_AI_VOICE_ENABLED = false).")
            return

        prepare_runtime()

        self._stop_event.clear()
        self._worker_thread = threading.Thread(target = self._run, name = "voice-pipeline", daemon = True)
        self._worker_thread.start()

    def stop(self) -> None:
        self._stop_event.set()

        if self._microphone is not None:
            self._microphone.stop()

        for thread in (self._worker_thread, self._unloader_thread):
            if thread is not None:
                thread.join(timeout = FRAME_READ_TIMEOUT_SEC * 2)

        self._worker_thread = None
        self._unloader_thread = None
        self._microphone = None

        if self._transcriber is not None:
            self._transcriber.unload()
            self._transcriber = None

        if self._speaker is not None:
            try:
                self._speaker.close()
            except Exception:
                logger.exception("A felolvaso lezarasa hibara futott.")
            self._speaker = None

        if self._dialog is not None:
            if self._owns_dialog:
                try:
                    self._dialog.close()
                except Exception:
                    logger.exception("A parbeszed-kezelo lezarasa hibara futott.")
            self._dialog = None

        self._set_state(VoicePipelineState.IDLE)

    def _set_state(self, state: VoicePipelineState) -> None:
        if state == self._state:
            return

        self._state = state
        logger.info("Hangallapot: %s", state.value)

        if self._on_state_change is not None:
            try:
                self._on_state_change(state)
            except Exception:
                logger.exception("Az allapot-callback hibara futott.")

    def _emit_transcription(self, transcription: Transcription) -> None:
        if self._on_transcription is None:
            return

        try:
            self._on_transcription(transcription)
        except Exception:
            logger.exception("A transzkripcio-callback hibara futott.")

    def _emit_response(self, exchange: Exchange) -> None:
        if self._on_response is None:
            return

        try:
            self._on_response(exchange)
        except Exception:
            logger.exception("A valasz-callback hibara futott.")

    def _build_components(self):
        settings = self._settings

        detector = WakeWordDetector(
            model = settings.wake_word_model,
            threshold = settings.wake_word_threshold,
            patience = settings.wake_word_patience,
            rearm_sec = settings.wake_rearm_sec,
            inference_framework = settings.inference_framework,
        )
        recorder = UtteranceRecorder(
            silence_detector = SilenceDetector(
                threshold = settings.silence_threshold,
                silence_duration_sec = settings.silence_duration_sec,
            ),
            max_utterance_sec = settings.max_utterance_sec,
            speech_start_timeout_sec = settings.speech_start_timeout_sec,
        )
        transcriber = WhisperTranscriber(
            model_size = settings.stt_model,
            cpu_fallback_model = settings.stt_cpu_fallback_model,
            compute_type = settings.stt_compute_type,
            cpu_compute_type = settings.stt_cpu_compute_type,
            cpu_threads = settings.stt_cpu_threads,
            language = settings.stt_language,
            beam_size = settings.stt_beam_size,
            idle_unload_sec = settings.stt_idle_unload_sec,
            force_cpu = settings.stt_force_cpu,
            data_dir = settings.stt_data_dir,
        )
        microphone = MicrophoneStream(
            device_name = settings.input_device_name,
            gain = settings.input_gain,
            ring_buffer_sec = RING_BUFFER_SEC,
            named_wait_sec = settings.mic_named_wait_sec,
            watchdog_timeout_sec = settings.mic_watchdog_timeout_sec,
        )
        dialog = self._dialog if self._dialog is not None else build_dialog_manager(settings)
        speaker = build_speaker(settings)
        return detector, recorder, transcriber, microphone, dialog, speaker

    def _run(self) -> None:
        try:
            detector, recorder, transcriber, microphone, dialog, speaker = self._build_components()
        except Exception:
            logger.exception("A hangfeldolgozo pipeline nem indult el -> a backend tovabb fut.")
            self._set_state(VoicePipelineState.IDLE)
            return

        self._transcriber = transcriber
        self._microphone = microphone
        self._dialog = dialog
        self._speaker = speaker

        try:
            microphone.start()
        except Exception:
            logger.exception("A mikrofon nem nyithato meg -> a hangfigyeles kikapcsolva.")
            self._set_state(VoicePipelineState.IDLE)
            return

        self._start_unloader(transcriber)
        self._set_state(VoicePipelineState.LISTENING)

        while not self._stop_event.is_set():
            if self._dictation_requested.is_set():
                self._dictation_requested.clear()
                self._run_dictation(microphone, recorder, transcriber, detector)
                continue
            frame = microphone.read(timeout = FRAME_READ_TIMEOUT_SEC)
            if frame is None:
                continue

            if self.wake_word_paused:
                continue

            if detector.process(frame) is None:
                continue

            self._handle_wake_word(microphone, recorder, transcriber, detector)

        self._set_state(VoicePipelineState.IDLE)

    @property
    def wake_word_paused(self) -> bool:
        return time.monotonic() < self._wake_word_paused_until

    def pause_wake_word(self, paused: bool) -> None:
        if paused != self.wake_word_paused:
            logger.info("Ebresztoszo: %s.", "szunetel" if paused else "ujra figyel")

        self._wake_word_paused_until = time.monotonic() + WAKE_WORD_PAUSE_SEC if paused else 0.0

    def dictate(self, timeout_sec: float = DICTATION_TIMEOUT_SEC) -> str | None:
        if self._state is not VoicePipelineState.LISTENING:
            return None

        self._dictation_text = ""
        self._dictation_done.clear()
        self._dictation_cancel.clear()
        self._dictation_requested.set()

        if not self._dictation_done.wait(timeout = timeout_sec):
            self._dictation_requested.clear()
            return None

        return self._dictation_text

    def cancel_dictation(self) -> None:
        self._dictation_cancel.set()

    def _run_dictation(self, microphone, recorder, transcriber, detector) -> None:
        self._set_state(VoicePipelineState.RECORDING)
        microphone.drain()

        utterance = recorder.record(
            read_frame = lambda: microphone.read(timeout = FRAME_READ_TIMEOUT_SEC),
            preroll = None,
            should_stop = lambda: self._stop_event.is_set() or self._dictation_cancel.is_set(),
        )

        text = ""

        if utterance.has_speech:
            self._set_state(VoicePipelineState.PROCESSING)

            try:
                text = transcriber.transcribe(utterance.audio).text
            except Exception:
                logger.exception("A diktalas transzkripcioja sajnos hibara futott.")

        self._dictation_text = text
        self._dictation_done.set()

        microphone.drain()
        microphone.ring_buffer.clear()
        detector.reset()
        self._set_state(VoicePipelineState.LISTENING)

    def _handle_wake_word(self, microphone, recorder, transcriber, detector) -> None:
        use_preroll = True
        await_confirmation = False

        while not self._stop_event.is_set():
            await_confirmation = self._one_exchange(
                microphone, recorder, transcriber, use_preroll, await_confirmation
            )

            if not await_confirmation:
                break

            logger.info("Az asszisztens kerdezett -> a valaszt ebresztoszo nelkul varjuk.")
            use_preroll = False

        microphone.drain()
        microphone.ring_buffer.clear()
        detector.reset()
        self._set_state(VoicePipelineState.LISTENING)

    def _one_exchange(self, microphone, recorder, transcriber, use_preroll: bool, await_confirmation: bool = False) -> bool:
        self._set_state(VoicePipelineState.RECORDING)

        preroll = microphone.read_preroll(self._settings.preroll_sec) if use_preroll else None
        microphone.drain()

        utterance = recorder.record(
            read_frame = lambda: microphone.read(timeout = FRAME_READ_TIMEOUT_SEC),
            preroll = preroll,
            should_stop = self._stop_event.is_set
        )

        logger.info(
            "Felvetel vege: %.2f mp (%s)", utterance.duration_sec, utterance.end_reason
        )

        if not utterance.has_speech:
            return False

        self._set_state(VoicePipelineState.PROCESSING)

        prompt = CONFIRM_PROMPT if await_confirmation else None

        try:
            transcription = transcriber.transcribe(utterance.audio, initial_prompt = prompt)
        except Exception:
            logger.exception("A transzkripcio hibara futott.")
            return False

        if transcription.is_empty:
            return False

        self._emit_transcription(transcription)
        exchange = self._answer(transcription.text)

        if exchange is not None:
            self._speak(exchange.result.text)

        return self._dialog is not None and self._dialog.awaiting_confirmation

    def _speak(self, text: str) -> None:
        if self._speaker is None:
            return

        self._set_state(VoicePipelineState.SPEAKING)

        try:
            self._speaker.speak(text)
        except Exception:
            logger.exception("A felolvasas hibara futott.")

    def _answer(self, text: str) -> Exchange | None:
        if self._dialog is None:
            return None

        try:
            exchange = self._dialog.handle(text)
        except Exception:
            logger.exception("A valaszadas hibara futott.")
            return None

        if exchange is None:
            return None

        result = exchange.result
        logger.info(
            "Valasz (%s, ok = %s): %s", result.intent.value, result.ok, result.text
        )
        self._emit_response(exchange)
        return exchange

    def _start_unloader(self, transcriber: WhisperTranscriber) -> None:
        def loop() -> None:
            while not self._stop_event.wait(UNLOADER_INTERVAL_SEC):
                try:
                    transcriber.unload_if_idle()
                except Exception:
                    logger.exception("A Whisper felszabaditasa hibara futott.")

        self._unloader_thread = threading.Thread(target = loop, name = "whisper-unloader", daemon = True)
        self._unloader_thread.start()