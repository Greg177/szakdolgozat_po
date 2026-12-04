import logging
from typing import Any
from uuid import UUID

from fastapi import Request

logger = logging.getLogger(__name__)

def get_orchestrator(http_request: Request) -> Any | None:
    return getattr(http_request.app.state, "orchestrator", None)

def current_session_id(http_request: Request) -> UUID | None:
    orchestrator = get_orchestrator(http_request)

    if orchestrator is None:
        return None

    try:
        return orchestrator.current_session_id()
    except Exception:
        logger.exception("A jelenlegi beszelgetes lekerdezese hibara futott.")
        return None

def adopt_session(http_request: Request, session_id: UUID) -> None:
    orchestrator = get_orchestrator(http_request)

    if orchestrator is None:
        return

    try:
        orchestrator.adopt_session(session_id)
    except Exception:
        logger.exception("A beszelgetes atvetele a hangoldalon hibara futott.")