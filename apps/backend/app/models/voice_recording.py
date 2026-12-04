from uuid import UUID, uuid4

from sqlalchemy import Float, ForeignKey, String
from sqlalchemy.dialects.postgresql import UUID as PgUUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.mixins import CreatedAtMixin


class VoiceRecording(CreatedAtMixin, Base):
    __tablename__ = "voice_recordings"

    id: Mapped[UUID] = mapped_column(PgUUID(as_uuid = True), primary_key = True, default = uuid4)
    message_id: Mapped[UUID] = mapped_column(
        PgUUID(as_uuid = True), ForeignKey("messages.id", ondelete = "CASCADE")
    )
    direction: Mapped[str] = mapped_column(String)
    file_path: Mapped[str] = mapped_column(String)
    duration_sec: Mapped[float | None] = mapped_column(Float, nullable = True)
    transcript: Mapped[str | None] = mapped_column(String, nullable = True)