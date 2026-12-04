from datetime import datetime

from sqlalchemy import CheckConstraint, Float, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base

class AppSettings(Base):
    __tablename__ = "app_settings"
    __table_args__ = (CheckConstraint("id = 1", name = "app_settings_single_row"),)

    id: Mapped[int] = mapped_column(Integer, primary_key = True, autoincrement = False, default = 1)
    language: Mapped[str] = mapped_column(String, default = "hu")
    wake_word: Mapped[str | None] = mapped_column(String, nullable = True)
    wake_word_threshold: Mapped[float] = mapped_column(Float, default = 0.5)
    stt_model: Mapped[str] = mapped_column(String, default = "small")
    tts_voice: Mapped[str] = mapped_column(String, default = "hu")
    llm_model: Mapped[str | None] = mapped_column(String, nullable = True)
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now(), onupdate=func.now())
    models_dir: Mapped[str | None] = mapped_column(String, nullable = True)