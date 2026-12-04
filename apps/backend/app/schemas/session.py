from datetime import datetime
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, StringConstraints

TITLE_MIN_LENGTH = 1
TITLE_MAX_LENGTH = 200

SessionTitle = Annotated[
    str,
    StringConstraints(
        strip_whitespace = True,
        min_length = TITLE_MIN_LENGTH,
        max_length = TITLE_MAX_LENGTH,
    ),
]

class MessageRead(BaseModel):
    model_config = ConfigDict(from_attributes = True)

    id: UUID
    role: str
    content: str
    input_mode: str | None
    created_at: datetime

class SessionRead(BaseModel):
    model_config = ConfigDict(from_attributes = True)

    id: UUID
    title: str
    source: str
    created_at: datetime
    updated_at: datetime

class SessionDetail(SessionRead):
    messages: list[MessageRead]

class SessionRename(BaseModel):
    title: SessionTitle

class ActiveSession(BaseModel):
    session_id: UUID | None