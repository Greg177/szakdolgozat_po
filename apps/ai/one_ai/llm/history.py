import logging
import time
from collections import deque
from dataclasses import dataclass
from typing import Callable

logger = logging.getLogger(__name__)

ROLE_USER = "user"
ROLE_ASSISTANT = "assistant"

@dataclass(frozen = True)
class Turn:
    request: str
    response: str
    at: float

class ConversationHistory:
    def __init__(
            self,
            max_turns: int = 3,
            ttl_sec: float = 300.0,
            clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._max_turns = max_turns
        self._ttl_sec = ttl_sec
        self._clock = clock
        self._turns: deque[Turn] = deque()

    @property
    def enabled(self) -> bool:
        return self._max_turns > 0

    def __len__(self) -> int:
        return len(self._turns)

    def remember(self, request: str, response: str) -> None:
        if not self.enabled:
            return

        if not request.strip() or not response.strip():
            return

        self._turns.append(Turn(request = request, response = response, at = self._clock()))
        self._forget_old()

    def messages(self) -> list[dict[str, str]]:
        self._forget_old()

        messages: list[dict[str, str]] = []

        for turn in self._turns:
            messages.append({"role": ROLE_USER, "content": turn.request})
            messages.append({"role": ROLE_ASSISTANT, "content": turn.response})

        return messages

    def clear(self) -> None:
        if self._turns:
            logger.info("Elozmeny torolve (%d fordulo).", len(self._turns))

        self._turns.clear()

    def _forget_old(self) -> None:
        deadline = self._clock() - self._ttl_sec

        while self._turns and self._turns[0].at < deadline:
            self._turns.popleft()

        while len(self._turns) > self._max_turns:
            self._turns.popleft()