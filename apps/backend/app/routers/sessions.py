from uuid import UUID

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.orm import Session

from app.core.api_responses import NOT_FOUND_RESPONSE
from app.core.exceptions import SessionNotFound
from app.core.orchestrator_access import current_session_id
from app.db.session import get_db
from app.repositories import message_repository, session_repository
from app.schemas.session import ActiveSession, MessageRead, SessionDetail, SessionRead, SessionRename

router = APIRouter(prefix = "/api", tags = ["sessions"])

@router.get("/sessions", response_model = list[SessionRead])
def list_sessions(db: Session = Depends(get_db)) -> list[SessionRead]:
    sessions = session_repository.list_sessions(db)
    return [SessionRead.model_validate(session) for session in sessions]

@router.get("/sessions/active", response_model = ActiveSession)
def get_active_session(http_request: Request) -> ActiveSession:
    return ActiveSession(session_id = current_session_id(http_request))

@router.get(
    "/sessions/{session_id}",
    response_model = SessionDetail,
    responses = NOT_FOUND_RESPONSE,
)
def get_session(session_id: UUID, db: Session = Depends(get_db)) -> SessionDetail:
    session = session_repository.get_session(db, session_id)

    if session is None:
        raise SessionNotFound(session_id)

    messages = message_repository.get_messages(db, session_id)

    return SessionDetail(
        **SessionRead.model_validate(session).model_dump(),
        messages = [MessageRead.model_validate(message) for message in messages]
    )

@router.patch(
    "/sessions/{session_id}",
    response_model = SessionRead,
    responses = NOT_FOUND_RESPONSE,
)
def rename_session(
    session_id: UUID,
    request: SessionRename,
    db: Session = Depends(get_db)
) -> SessionRead:
    session = session_repository.get_session(db, session_id)

    if session is None:
        raise SessionNotFound(session_id)

    renamed = session_repository.rename_session(db, session, request.title)

    return SessionRead.model_validate(renamed)

@router.delete(
    "/sessions/{session_id}",
    status_code = status.HTTP_204_NO_CONTENT,
    responses = NOT_FOUND_RESPONSE,
)
def delete_session(session_id: UUID, db: Session = Depends(get_db)) -> None:
    session = session_repository.get_session(db, session_id)

    if session is None:
        raise SessionNotFound(session_id)

    session_repository.delete_session(db, session)