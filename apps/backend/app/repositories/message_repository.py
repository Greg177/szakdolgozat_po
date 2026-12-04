from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.message import Message

def add_message(
    db: Session,
    session_id: UUID,
    role: str,
    content: str,
    input_mode: str | None = None,
) -> Message:
    message = Message(session_id=session_id, role=role, content=content, input_mode=input_mode)
    db.add(message)
    db.commit()
    db.refresh(message)
    return message


def get_messages(db: Session, session_id: UUID) -> list[Message]:
    statement = (
        select(Message)
        .where(Message.session_id == session_id)
        .order_by(Message.created_at)
    )
    return list(db.scalars(statement))