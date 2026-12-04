import logging

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.exc import SQLAlchemyError

from app.core.orchestrator import Orchestrator
from app.db.session import SessionLocal
from app.repositories import settings_repository
from app.routers import chat, models, voice, sessions
from app.core.error_handlers import register_error_handlers
from app.core.logging_config import configure_logging
from app.models.app_settings import AppSettings


logger = logging.getLogger(__name__)

ALLOWED_ORIGINS = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
]

def load_saved_llm_model() -> AppSettings:
    try:
        with SessionLocal() as db:
            return settings_repository.get_app_settings(db)
    except SQLAlchemyError:
        logger.exception("A mentett beallitasok nem olvashatok -> nincs mappa es modell beallitva")
        return AppSettings()

@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    saved = load_saved_llm_model()
    orchestrator = Orchestrator(llm_model= saved.llm_model, models_dir= saved.models_dir)
    orchestrator.start()
    app.state.orchestrator = orchestrator
    yield
    orchestrator.stop()

configure_logging()

app = FastAPI(title="Project One Backend", version="0.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_methods=["GET", "POST", "PATCH", "DELETE"],
    allow_headers=["Content-Type"]
)

register_error_handlers(app)

app.include_router(chat.router)
app.include_router(voice.router)
app.include_router(sessions.router)
app.include_router(models.router)

@app.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "ok"}