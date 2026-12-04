import logging
import queue
import threading
import time

import numpy as np
import sounddevice as sd

from one_ai.audio.constants import (
    CHANNELS,
    DTYPE,
    FRAME_SAMPLES,
    INT16_MAX,
    INT16_MIN,
    SAMPLE_RATE,
)
from one_ai.audio.devices import describe_device, find_input_device, refresh_device_list
from one_ai.audio.ring_buffer import AudioRingBuffer

logger = logging.getLogger(__name__)

QUEUE_MAX_FRAMES = 64
DEVICE_POLL_INTERVAL_SEC = 2.0
WATCHDOG_POLL_INTERVAL_SEC = 1.0
WATCHDOG_RETRY_DELAY_SEC = 5.0
DEFAULT_RING_BUFFER_SEC = 10.0
DEFAULT_READ_TIMEOUT_SEC = 1.0

class MicrophoneStream:
    def __init__(
            self,
            device_name: str | None = None,
            gain: float = 1.0,
            ring_buffer_sec: float = DEFAULT_RING_BUFFER_SEC,
            named_wait_sec: float = 30.0,
            watchdog_timeout_sec: float = 3.0,
    ) -> None:
        self._device_name = device_name
        self._gain = gain
        self._named_wait_sec = named_wait_sec
        self._watchdog_timeout_sec = watchdog_timeout_sec

        self._queue: queue.Queue[np.ndarray] = queue.Queue(maxsize = QUEUE_MAX_FRAMES)
        self._ring_buffer = AudioRingBuffer(int(SAMPLE_RATE * ring_buffer_sec))

        self._stream: sd.InputStream | None = None
        self._stream_lock = threading.Lock()
        self._last_callback_at = 0.0
        self._dropped_frames = 0

        self._watchdog_thread: threading.Thread | None = None
        self._stop_event = threading.Event()

    @property
    def ring_buffer(self) -> AudioRingBuffer:
        return self._ring_buffer

    @property
    def dropped_frames(self) -> int:
        return self._dropped_frames

    def start(self) -> None:
        if self._watchdog_thread is not None:
            return

        self._stop_event.clear()
        self._open_stream()

        self._watchdog_thread = threading.Thread(
            target = self._watchdog_loop, name = "mic-watchdog", daemon = True
        )
        self._watchdog_thread.start()

    def stop(self) -> None:
        self._stop_event.set()

        if self._watchdog_thread is not None:
            self._watchdog_thread.join(timeout = WATCHDOG_POLL_INTERVAL_SEC * 2)
            self._watchdog_thread = None

        self._close_stream()

    def read(self, timeout: float = DEFAULT_READ_TIMEOUT_SEC) -> np.ndarray | None:
        try:
            frame = self._queue.get(timeout = timeout)
        except queue.Empty:
            return None

        self._ring_buffer.extend(frame)
        return frame

    def read_preroll(self, seconds: float) -> np.ndarray:
        return self._ring_buffer.get_recent(int(seconds * SAMPLE_RATE))

    def drain(self) -> None:
        while True:
            try:
                self._queue.get_nowait()
            except queue.Empty:
                return

    def __enter__(self) -> "MicrophoneStream":
        self.start()
        return self

    def __exit__(self, exc_type, exc_value, traceback) -> None:
        self.stop()

    def _on_audio(self, indata, frames, time_info, status) -> None:
        if status:
            logger.debug("Hangbemeneti allapot: %s", status)

        self._last_callback_at = time.monotonic()

        if self._gain != 1.0:
            frame = np.clip(
                indata[:, 0].astype(np.int32) * self._gain, INT16_MIN, INT16_MAX
            ).astype(np.int16)
        else:
            frame = indata[:, 0].copy()

        try:
            self._queue.put_nowait(frame)
        except queue.Full:
            self._dropped_frames += 1

    def _resolve_device(self) -> int | None:
        deadline = time.monotonic() + self._named_wait_sec

        while True:
            device_index, found_by_name = find_input_device(self._device_name)

            if found_by_name or not self._device_name:
                return device_index

            if time.monotonic() >= deadline:
                logger.warning(
                    "'%s' nem jelent meg a varakozasi ido alatt -> rendszer alapertelmezett mikrofon.",
                    self._device_name,
                )
                return None

            logger.info("Varakozas a(z) '%s' mikrofon enumeralasara...", self._device_name)
            time.sleep(DEVICE_POLL_INTERVAL_SEC)
            refresh_device_list()

    def _open_stream(self) -> None:
        device_index = self._resolve_device()

        stream = sd.InputStream(
            samplerate = SAMPLE_RATE,
            blocksize = FRAME_SAMPLES,
            device = device_index,
            channels = CHANNELS,
            dtype = DTYPE,
            callback = self._on_audio,
        )
        stream.start()

        with self._stream_lock:
            self._stream = stream

        self._last_callback_at = time.monotonic()
        logger.info("Mikrofon megnyitva: '%s'", describe_device(device_index))

    def _close_stream(self) -> None:
        with self._stream_lock:
            stream = self._stream
            self._stream = None

        if stream is None:
            return

        try:
            stream.abort(ignore_errors = True)
            stream.close(ignore_errors = True)
        except Exception as error:
            logger.debug("A regi stream zarasa sikertelen: '%s'", error)

    def _watchdog_loop(self) -> None:
        while not self._stop_event.wait(WATCHDOG_POLL_INTERVAL_SEC):
            silent_for = time.monotonic() - self._last_callback_at

            if silent_for < self._watchdog_timeout_sec:
                continue

            logger.warning(
                "A mikrofon %.1f masodperce nem ad callbacket -> stream ujranyitasa.", silent_for
            )
            self._close_stream()

            try:
                refresh_device_list()
                self._open_stream()
                logger.info("A mikrofon stream helyreallt.")
            except Exception as error:
                logger.error(
                    "A mikrofon ujranyitasa sikertelen: %s -> ujraprobalas %.0f mp mulva.",
                    error, WATCHDOG_RETRY_DELAY_SEC,
                )
                self._stop_event.wait(WATCHDOG_RETRY_DELAY_SEC)