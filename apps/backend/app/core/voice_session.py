import logging
import threading
import time
from collections.abc import Callable
from contextlib import closing
from uuid import UUID

from sqlalchemy.orm import Session

from app.db.session import SessionLocal
from app.repositories import message_repository, session_repository

logger = logging.getLogger(__name__)

SOURCE_VOICE = "voice"
INPUT_MODE_VOICE = "voice"
ROLE_USER = "user"
ROLE_ASSISTANT = "assistant"

TITLE_MAX_LENGTH = 50
IDLE_TIMEOUT_SEC = 300.0

class VoiceSessionRecorder:
    def __init__(
            self,
            session_factory: Callable[[], Session] = SessionLocal,
            create_session = session_repository.create_session,
            get_session = session_repository.get_session,
            touch_session = session_repository.touch_session,
            add_message = message_repository.add_message,
            idle_timeout_sec: float = IDLE_TIMEOUT_SEC,
            clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._session_factory = session_factory
        self._create_session = create_session
        self._get_session = get_session
        self._touch_session = touch_session
        self._add_message = add_message
        self._idle_timeout_sec = idle_timeout_sec
        self._clock = clock

        self._session_id: UUID | None = None
        self._last_activity_at = 0.0
        self._lock = threading.Lock()

    @property
    def session_id(self) -> UUID | None:
        with self._lock:
            return self._session_id

    def current_session_id(self) -> UUID | None:
        with self._lock:
            if self._session_id is None:
                return None

            if self._is_idle():
                return None

            return self._session_id

    def adopt(self, session_id: UUID) -> None:
        with self._lock:
            self._session_id = session_id
            self._last_activity_at = self._clock()

    def record(self, request: str, answer: str) -> None:
        question = request.strip()
        reply = answer.strip()

        if not question or not reply:
            logger.info("Ures a kerdes vagy a valasz -> nincs mit elmenteni.")
            return

        with self._lock:
            try:
                self._write(question, reply)
            except Exception:
                logger.exception(
                    "A hang-munkamenet mentese hibara futott -> a hangfigyeles tovabb fut."
                )

    def _write(self, question: str, reply: str) -> None:
        with closing(self._session_factory()) as db:
            session = self._active_session(db, question)

            self._add_message(
                db, session.id, role = ROLE_USER,
                content = question, input_mode = INPUT_MODE_VOICE,
            )
            self._add_message(
                db, session.id, role = ROLE_ASSISTANT,
                content = reply, input_mode = INPUT_MODE_VOICE,
            )
            self._touch_session(db, session)
        self._last_activity_at = self._clock()

    def _active_session(self, db: Session, first_question: str):
        if self._session_id is not None and not self._is_idle():
            session = self._get_session(db, self._session_id)

            if session is not None:
                return session

            logger.warning(
                "A hang-munkamenet (%s) nincs meg az adatbazisban -> ujat nyitunk.",
                self._session_id,
            )

        session = self._create_session(
            db, title = self._title(first_question), source = SOURCE_VOICE
        )
        self._session_id = session.id
        logger.info("Uj hang-munkamenet: %s ('%s')", session.id, session.title)
        return session

    def _is_idle(self) -> bool:
        return self._clock() - self._last_activity_at > self._idle_timeout_sec

    @staticmethod
    def _title(question: str) -> str:
        return question[:TITLE_MAX_LENGTH]