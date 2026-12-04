from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.core.api_responses import NOT_FOUND_RESPONSE
from app.core.exceptions import SessionNotFound
from app.core.orchestrator_access import adopt_session, get_orchestrator
from app.db.session import get_db
from app.repositories import message_repository, session_repository
from app.schemas.chat import ChatRequest, ChatResponse

router = APIRouter(prefix = "/api", tags = ["chat"])

SESSION_TITLE_MAX_LENGTH = 50
INPUT_MODE_TEXT = "text"
SOURCE_TEXT = "text"

TEXT_NO_ANSWER = "Most nem tudok valaszolni: a szandekfelismero lanc nem elerheto."

@router.post("/chat", response_model = ChatResponse, responses = NOT_FOUND_RESPONSE)
def send_chat_message(request: ChatRequest, http_request: Request, db: Session = Depends(get_db)) -> ChatResponse:
    session = resolve_session(request, db)

    message_repository.add_message(
        db, session.id, role = "user",
        content = request.message, input_mode = INPUT_MODE_TEXT,
    )

    reply_text = answer_text(http_request, request.message)

    message_repository.add_message(
        db, session.id, role = "assistant",
        content = reply_text, input_mode = INPUT_MODE_TEXT
    )

    session_repository.touch_session(db, session)

    adopt_session(http_request, session.id)
    
    return ChatResponse(reply = reply_text, session_id = session.id)

def resolve_session(request: ChatRequest, db: Session):
    if request.session_id is None:
        return session_repository.create_session(
            db, title = request.message[:SESSION_TITLE_MAX_LENGTH], source = SOURCE_TEXT
        )

    session = session_repository.get_session(db, request.session_id)

    if session is None:
        raise SessionNotFound(request.session_id)

    return session

def answer_text(http_request: Request, message: str) -> str:
    orchestrator = get_orchestrator(http_request)

    if orchestrator is None:
        return TEXT_NO_ANSWER

    exchange = orchestrator.handle_text(message)

    if exchange is None:
        return TEXT_NO_ANSWER

    return exchange.result.text