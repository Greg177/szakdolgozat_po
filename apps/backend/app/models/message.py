from uuid import UUID, uuid4

from sqlalchemy import ForeignKey, String
from sqlalchemy.dialects.postgresql import UUID as PgUUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.mixins import CreatedAtMixin

class Message(CreatedAtMixin, Base):
    __tablename__ = "messages"

    id: Mapped[UUID] = mapped_column(PgUUID(as_uuid = True), primary_key = True, default = uuid4)
    session_id: Mapped[UUID] = mapped_column(
        PgUUID(as_uuid = True), ForeignKey("sessions.id", ondelete = "CASCADE")
    )
    role: Mapped[str] = mapped_column(String)
    content: Mapped[str] = mapped_column(String)
    input_mode: Mapped[str | None] = mapped_column(String, nullable = True)