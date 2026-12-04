import logging
import os
import shutil
import subprocess
import time
import urllib.request

from pathlib import Path

logger= logging.getLogger(__name__)

OLLAMA_HOST= "127.0.0.1:11435"
OLLAMA_URL= f"http://{OLLAMA_HOST}"
STARTUP_TIMEOUT_SEC= 10.0
STOP_TIMEOUT_SEC= 5.0
IS_WINDOWS= os.name == "nt"
WINDOW_OLLAMA_EXE= Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Ollama" / "ollama.exe"

def is_ollama_models_dir(path: str) -> bool:
    root = Path(path)
    return (root / "manifests").is_dir() and (root / "blobs").is_dir()

def find_ollama() -> str:
    return shutil.which("ollama") or str(WINDOW_OLLAMA_EXE)

class OllamaServer:
    def __init__(self) -> None:
        self._process: subprocess.Popen | None = None

    def start(self, models_dir: str) -> None:
        self.stop()

        env= {**os.environ, "OLLAMA_HOST": OLLAMA_HOST, "OLLAMA_MODELS": models_dir}
        self._process= subprocess.Popen(
            [find_ollama(), "serve"],
            env= env,
            stdout= subprocess.DEVNULL,
            stderr= subprocess.DEVNULL,
            creationflags= getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        logger.info("Sajat Ollama indul (%s, mappa: %s)", OLLAMA_HOST, models_dir)
        self._until_ready()

    def stop(self) -> None:
        if self._process is None:
            return

        if IS_WINDOWS:
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(self._process.pid)], capture_output=True)
        else:
            self._process.terminate()

        try:
            self._process.wait(timeout= STOP_TIMEOUT_SEC)
        except subprocess.TimeoutExpired:
            self._process.kill()

        self._process= None

    def _until_ready(self) -> None:
        deadline= time.monotonic() + STARTUP_TIMEOUT_SEC

        while time.monotonic() < deadline:
            try:
                urllib.request.urlopen(f"{OLLAMA_URL}/api/tags", timeout= 1.0).close()
                return
            except OSError:
                time.sleep(0.1)

        logger.warning("A sajat Ollama %s mp alatt nem valaszolt.", STARTUP_TIMEOUT_SEC)