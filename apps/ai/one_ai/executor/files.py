import logging
import os
import time
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from one_ai.text import normalize

logger = logging.getLogger(__name__)

DEFAULT_USER_DIRS: tuple[str, ...] = (
    r"%UserProfile%\Desktop",
    r"%UserProfile%\Documents",
    r"%UserProfile%\Downloads",
    r"%UserProfile%\Pictures",
    r"%OneDrive%\Desktop",
    r"%OneDrive%\Dokumentumok",
    r"%OneDrive%\Documents",
)

SKIPPED_DIRECTORIES = frozenset({
    "node_modules", "__pycache__", ".git", ".venv", "venv", "site-packages",
    "$recycle.bin", "system volume information", "appdata",
})

@dataclass(frozen = True)
class FileHit:
    path: Path
    is_dir: bool

    @property
    def name(self) -> str:
        return self.path.name

def default_search_roots(extra_roots: str = "") -> list[str]:
    roots: list[str] = []

    for directory in DEFAULT_USER_DIRS:
        expanded = os.path.expandvars(directory)
        if os.path.isdir(expanded) and expanded not in roots:
            roots.append(expanded)

    for directory in extra_roots.split(";"):
        expanded = os.path.expandvars(directory.strip())
        if expanded and os.path.isdir(expanded) and expanded not in roots:
            roots.append(expanded)

    return roots

def search_files(
        query: str,
        roots: list[str],
        max_results: int = 10,
        timeout_sec: float = 5.0,
        max_depth: int = 6,
        clock: Callable[[], float] = time.monotonic,
) -> list[FileHit]:
    needle = normalize(query)

    if not needle or not roots:
        return []

    deadline = clock() + timeout_sec
    queue: deque[tuple[str, int]] = deque((root, 0) for root in roots)
    hits: list[FileHit] = []
    seen: set[str] = set()

    while queue and len(hits) < max_results:
        if clock() >= deadline:
            logger.warning(
                "A fajlkereses idokorlatba utkozott (%.1f mp) -> reszleges eredmeny.", timeout_sec
            )
            break

        directory, depth = queue.popleft()

        try:
            with os.scandir(directory) as entries:
                for entry in entries:
                    if entry.name.startswith("."):
                        continue

                    try:
                        is_dir = entry.is_dir(follow_symlinks = False)
                    except OSError:
                        continue

                    if needle in normalize(entry.name) and entry.path not in seen:
                        seen.add(entry.path)
                        hits.append(FileHit(path = Path(entry.path), is_dir = is_dir))

                        if len(hits) >= max_results:
                            break

                    if is_dir and depth < max_depth and entry.name.lower() not in SKIPPED_DIRECTORIES:
                        queue.append((entry.path, depth + 1))

        except OSError:
            continue

    return hits