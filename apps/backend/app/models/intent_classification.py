from uuid import UUID, uuid4

from sqlalchemy import ForeignKey, String
from sqlalchemy.dialects.postgresql import JSONB, UUID as PgUUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.mixins import CreatedAtMixin

class IntentClassification(CreatedAtMixin, Base):
    __tablename__ = "intent_classifications"

    id: Mapped[UUID] = mapped_column(PgUUID(as_uuid = True), primary_key = True, default = uuid4)
    message_id: Mapped[UUID] = mapped_column(
        PgUUID(as_uuid = True), ForeignKey("messages.id", ondelete = "CASCADE")
    )
    intent: Mapped[String] = mapped_column(String)
    params: Mapped[dict | None] = mapped_column(JSONB, nullable = True)
    raw_output: Mapped[str | None] = mapped_column(String, nullable = True)
    llm_model: Mapped[str | None] = mapped_column(String, nullable = True)