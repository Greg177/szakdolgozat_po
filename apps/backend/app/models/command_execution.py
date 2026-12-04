from uuid import UUID, uuid4

from sqlalchemy import Boolean, ForeignKey, String
from sqlalchemy.dialects.postgresql import UUID as PgUUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.mixins import CreatedAtMixin


class CommandExecution(CreatedAtMixin, Base):
    __tablename__ = "command_executions"

    id: Mapped[UUID] = mapped_column(PgUUID(as_uuid = True), primary_key = True, default = uuid4)
    intent_id: Mapped[UUID] = mapped_column(
        PgUUID(as_uuid = True), ForeignKey("intent_classifications.id", ondelete = "CASCADE")
    )
    command_type: Mapped[str] = mapped_column(String)
    command: Mapped[str] = mapped_column(String)
    was_whitelisted: Mapped[bool] = mapped_column(Boolean)
    status: Mapped[str] = mapped_column(String)
    result: Mapped[str | None] = mapped_column(String, nullable = True)