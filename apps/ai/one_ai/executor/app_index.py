import glob
import logging
import os
import subprocess
import threading
from pathlib import Path

from one_ai.text import normalize

logger = logging.getLogger(__name__)

MIN_NAME_LENGTH = 3

DEFAULT_SHORTCUT_DIRS: tuple[str, ...] = (
    r"%ProgramData%\Microsoft\Windows\Start Menu\Programs",
    r"%AppData%\Microsoft\Windows\Start Menu\Programs",
    r"%Public%\Desktop",
    r"%UserProfile%\Desktop",
)

DEFAULT_EXECUTABLE_DIRS: tuple[str, ...] = (
    r"%ProgramFiles%",
    r"%ProgramFiles(x86)%",
    r"%LocalAppData%\Programs",
    r"%LocalAppData%\Microsoft\WindowsApps",
)

EXCLUDED_KEYWORDS = frozenset({
    "uninstall", "uninst", "update", "updater", "helper", "installer",
    "setup", "crash", "reporter", "redist", "vcredist", "dotnet",
    "runtime", "temp", "tmp",
})

EXECUTABLE_NAME_ALIASES: dict[str, str] = {
    "wt": "terminal",
}

DEFAULT_ALIASES: dict[str, tuple[str, ...]] = {
    "jegyzettomb": ("notepad",),
    "notepad": ("jegyzettomb", "notepad"),
    "szamologep": ("calculator", "calc"),
    "calculator": ("szamologep", "calculator", "calc"),
    "bongeszo": ("opera gx", "google chrome", "chrome", "firefox", "microsoft edge", "brave"),
    "browser": ("opera gx", "google chrome", "chrome", "firefox", "microsoft edge","brave"),
    "fajlkezelo": ("explorer",),
    "file explorer": ("explorer",),
    "terminal": ("terminal", "parancssor", "powershell"),
    "zene": ("spotify",),
    "kod": ("visual studio code",),
    "code": ("visual studio code",),
}

class AppIndex:
    def __init__(
            self,
            shortcut_dirs: tuple[str, ...] = DEFAULT_SHORTCUT_DIRS,
            executable_dirs: tuple[str, ...] = DEFAULT_EXECUTABLE_DIRS,
            aliases: dict[str, tuple[str, ...]] | None = None,
    ) -> None:
        self._shortcut_dirs = shortcut_dirs
        self._executable_dirs = executable_dirs
        self._aliases = aliases if aliases is not None else DEFAULT_ALIASES

        self._entries: dict[str, str] = {}
        self._lock = threading.Lock()
        self._ready = threading.Event()
        self._thread: threading.Thread | None = None

    @property
    def is_ready(self) -> bool:
        return self._ready.is_set()

    def __len__(self) -> int:
        with self._lock:
            return len(self._entries)

    def build(self) -> None:
        entries: dict[str, str] = {}

        for directory in self._shortcut_dirs:
            self._collect(directory, "*.lnk", entries)

        for directory in self._executable_dirs:
            self._collect(directory, "*.exe", entries)

        with self._lock:
            self._entries = entries

        self._ready.set()
        logger.info("Alkalmazas-index felepitve: %d bejegyzes.", len(entries))

    def build_async(self) -> None:
        if self._thread is not None:
            return

        self._thread = threading.Thread(target = self.build, name = "app-index", daemon = True)
        self._thread.start()

    def wait_until_ready(self, timeout_sec: float) -> bool:
        return self._ready.wait(timeout_sec)

    def resolve(self, name: str) -> str | None:
        key = normalize(name)

        if not key:
            return None

        with self._lock:
            entries = dict(self._entries)

        path = entries.get(key)
        if path is not None:
            return path

        for candidate in self._aliases.get(key, ()):
            path = entries.get(normalize(candidate))
            if path is not None:
                return path

        matches = [entry for entry in entries if entry.startswith(key)]
        if not matches:
            matches = [entry for entry in entries if key in entry]
        if not matches:
            return None

        return entries[min(matches, key = len)]

    def _collect(self, directory: str, pattern: str, entries: dict[str, str]) -> None:
        base = os.path.expandvars(directory)

        if not os.path.isdir(base):
            return

        try:
            found = glob.glob(os.path.join(base, "**", pattern), recursive = True)
        except OSError as error:
            logger.warning("Az app-index nem tudta bejarni a(z) %s mappat: %s", base, error)
            return

        for path in found:
            stem = Path(path).stem
            key = normalize(EXECUTABLE_NAME_ALIASES.get(stem.lower(), stem))

            if len(key) < MIN_NAME_LENGTH:
                continue

            if any(word in key for word in EXCLUDED_KEYWORDS):
                continue

            entries.setdefault(key, path)

def launch(path: str) -> None:
    starter = getattr(os, "startfile", None)

    if starter is not None:
        starter(path)
        return

    subprocess.Popen([path], shell = False)