from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import String, func
from sqlalchemy.dialects.postgresql import UUID as PgUUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.mixins import CreatedAtMixin

class ChatSession(CreatedAtMixin, Base):
    __tablename__ = "sessions"

    id: Mapped[UUID] = mapped_column(PgUUID(as_uuid = True), primary_key = True, default = uuid4)
    title: Mapped[str] = mapped_column(String)
    source: Mapped[str] = mapped_column(String)
    updated_at: Mapped[datetime] = mapped_column(server_default = func.now(), onupdate = func.now())