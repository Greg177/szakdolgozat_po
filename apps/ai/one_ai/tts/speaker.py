from __future__ import annotations

import json
import logging
import os
import queue
import subprocess
import sys
import threading
from collections.abc import Callable
from pathlib import Path

from one_ai.config import AiSettings, get_ai_settings

logger = logging.getLogger(__name__)

CHILD_ENV_OVERRIDES = {"PYTHONIOENCODING": "utf-8"}

DRAIN_IDLE_SEC = 0.35
FIRST_CHUNK_TIMEOUT_SEC = 30.0
READ_CHUNK_BYTES = 4096
CHANNELS = 1
SAMPLE_WIDTH_BYTES = 2

class PiperUnavailableError(RuntimeError):
    pass

SpawnFunction = Callable[[list[str]], subprocess.Popen]
SinkFactory = Callable[[int], "AudioSink"]

class AudioSink:
    def write(self, data: bytes) -> None:
        raise NotImplementedError

    def close(self) -> None:
        raise NotImplementedError

def load_sample_rate(data_dir: Path, voice: str) -> int:
    config_path = data_dir / f"{voice}.onnx.json"

    if not config_path.exists():
        raise PiperUnavailableError(
            f"A hangmodell configja nem talalhato: {config_path}. Letoltve van-e? python -m piper.download_voices {voice} --data-dir \"{data_dir}\""
        )

    try:
        config = json.loads(config_path.read_text(encoding = "utf-8"))
        return int(config["audio"]["sample_rate"])
    except (ValueError, KeyError, TypeError) as error:
        raise PiperUnavailableError(
            f"A hangmodell configuracioja nem olvashato ({config_path}): {error}"
        ) from error

def child_env() -> dict[str, str]:
    return {**os.environ, **CHILD_ENV_OVERRIDES}

def default_spawn(argv: list[str]) -> subprocess.Popen:
    return subprocess.Popen(
        argv,
        stdin = subprocess.PIPE,
        stdout = subprocess.PIPE,
        stderr = subprocess.DEVNULL,
        bufsize = 0,
        env = child_env(),
    )

def default_sink_factory(sample_rate: int) -> AudioSink:
    import sounddevice

    class SoundDeviceSink(AudioSink):
        def __init__(self) -> None:
            self._stream = sounddevice.RawOutputStream(
                samplerate = sample_rate,
                channels = CHANNELS,
                dtype = "int16",
            )
            self._stream.start()

        def write(self, data: bytes) -> None:
            self._stream.write(data)

        def close(self) -> None:
            self._stream.stop()
            self._stream.close()

    return SoundDeviceSink()

class PiperSpeaker:
    def __init__(
            self,
            voice: str,
            data_dir: Path | str,
            sample_rate: int | None = None,
            length_scale: float | None = None,
            volume: float = 1.0,
            drain_idle_sec: float = DRAIN_IDLE_SEC,
            spawn: SpawnFunction = default_spawn,
            sink_factory: SinkFactory = default_sink_factory,
    ) -> None:
        self._voice = voice
        self._data_dir = Path(data_dir)
        self._length_scale = length_scale
        self._volume = volume
        self._drain_idle_sec = drain_idle_sec
        self._spawn = spawn
        self._sink_factory = sink_factory

        self._sample_rate = (
            sample_rate if sample_rate is not None
            else load_sample_rate(self._data_dir, voice)
        )

        self._process: subprocess.Popen | None = None
        self._chunks: queue.Queue = queue.Queue()
        self._lock = threading.Lock()

    @property
    def sample_rate(self) -> int:
        return self._sample_rate

    @property
    def is_running(self) -> bool:
        return self._process is not None and self._process.poll() is None

    def argv(self) -> list[str]:
        argv = [
            sys.executable, "-m", "piper",
            "--model", self._voice,
            "--data-dir", str(self._data_dir),
            "--output-raw",
        ]

        if self._length_scale is not None:
            argv += ["--length-scale", str(self._length_scale)]

        if self._volume != 1.0:
            argv += ["--volume", str(self._volume)]

        return argv

    def speak(self, text: str) -> bool:
        line = self._to_single_line(text)

        if not line:
            return False

        with self._lock:
            try:
                self._ensure_process()
                return self._synthesize(line)
            except Exception:
                logger.exception("A felolvasas hibara futott -> a folyamat ujraindul a kovetkezonel.")
                self._discard_process()
                return False

    def close(self) -> None:
        with self._lock:
            self._discard_process()

    @staticmethod
    def _to_single_line(text: str) -> str:
        return " ".join(text.split())

    def _ensure_process(self) -> None:
        if self.is_running:
            return
        
        if self._process is not None:
            logger.warning("A Piper folyamat kilepett (%s) -> ujraindul.", self._process.poll())
            self._discard_process()

        self._chunks = queue.Queue()
        self._process = self._spawn(self.argv())

        if self._process.stdout is None or self._process.stdin is None:
            raise PiperUnavailableError("A Piper folyamat stdin/stdout nelkul indult.")

        self._start_reader(self._process.stdout, self._chunks)
        logger.info("Piper folyamat elindult: %s (%d Hz)", self._voice, self._sample_rate)

    @staticmethod
    def _start_reader(stream, sink: queue.Queue) -> None:
        def loop() -> None:
            try:
                while True:
                    data = stream.read(READ_CHUNK_BYTES)
                    if not data:
                        break
                    sink.put(data)
            except (OSError, ValueError):
                pass
            finally:
                sink.put(None)

        threading.Thread(target = loop, name = "piper-reader", daemon = True).start()

    def _synthesize(self, line: str) -> bool:
        assert self._process is not None and self._process.stdin is not None

        self._process.stdin.write(line.encode("utf-8") + b"\n")
        self._process.stdin.flush()

        sink: AudioSink | None = None
        total = 0

        try:
            while True:
                timeout = FIRST_CHUNK_TIMEOUT_SEC if total == 0 else self._drain_idle_sec

                try:
                    data = self._chunks.get(timeout = timeout)
                except queue.Empty:
                    break

                if data is None:
                    raise PiperUnavailableError("A Piper folyamat lezarta a kimenetet.")

                if sink is None:
                    sink = self._sink_factory(self._sample_rate)

                sink.write(data)
                total += len(data)

        finally:
            if sink is not None:
                sink.close()

        if total == 0:
            logger.warning("A Piper nem adott hangot erre: '%s'", line[:60])
            return False

        seconds = total / (self._sample_rate * SAMPLE_WIDTH_BYTES * CHANNELS)
        logger.info("Felolvasva %.2f mp (%d bajt): '%s'", seconds, total, line[:60])
        return True

    def _discard_process(self) -> None:
        process = self._process
        self._process = None

        if process is None:
            return

        for closable in (process.stdin, process.stdout):
            if closable is not None:
                try:
                    closable.close()
                except OSError:
                    pass

        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout = 5)
            except subprocess.TimeoutExpired:
                process.kill()

def build_speaker(settings: AiSettings | None = None) -> PiperSpeaker | None:
    settings = settings if settings is not None else get_ai_settings()

    if not settings.piper_enabled:
        logger.info("A felolvaso ki van kapcsolva (ONE_AI_PIPER_ENABLED = False).")
        return None

    try:
        speaker = PiperSpeaker(
              voice = settings.piper_voice,
              data_dir = settings.piper_data_dir,
              length_scale = settings.piper_length_scale,
              volume = settings.piper_volume,
          )
    except PiperUnavailableError as error:
         logger.warning("A felolvasas kimarad -> a valasz csak a kepernyon jelenik meg. %s", error)
         return None

    logger.info("Felolvasas bekapcsolva: %s (%d Hz)", settings.piper_voice, speaker.sample_rate)
    return speaker