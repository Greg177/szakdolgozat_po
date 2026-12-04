from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.session import ChatSession

def create_session(db: Session, title: str, source: str) -> ChatSession:
    session = ChatSession(title = title, source = source)
    db.add(session)
    db.commit()
    db.refresh(session)
    return session

def get_session(db: Session, session_id: UUID) -> ChatSession | None:
    return db.get(ChatSession, session_id)

def list_sessions(db: Session) -> list[ChatSession]:
    statement = select(ChatSession).order_by(ChatSession.updated_at.desc())
    return list(db.scalars(statement))

def rename_session(db: Session, session: ChatSession, title: str) -> ChatSession:
    session.title = title
    db.commit()
    db.refresh(session)
    return session

def touch_session(db: Session, session: ChatSession) -> None:
    session.updated_at = func.now()
    db.commit()

def delete_session(db: Session, session: ChatSession) -> None:
    db.delete(session)
    db.commit()