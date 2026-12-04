import logging

from typing import Any
from fastapi import APIRouter, Depends, Response, Request, status
from sqlalchemy.orm import Session

from app.core.exceptions import ModelNotInstalled, ModelDirInvalid
from app.core.ollama_server import is_ollama_models_dir
from app.core.orchestrator_access import get_orchestrator
from app.db.session import get_db
from app.repositories import settings_repository
from app.schemas.model import FolderSelect, InstalledModelRead, ModelSelect, ModelResponse

logger = logging.getLogger(__name__)

router = APIRouter(prefix= "/api", tags= ["models"])

def read_models(orchestrator: Any | None) -> tuple[list[Any], set[str]]:
    if orchestrator is None:
        return [], set()

    try:
        return orchestrator.installed_models(), orchestrator.models_on_cpu()
    except Exception as error:
        logger.warning("A modellista nem kerdezheto le: %s", error)
        return [], set()

@router.get("/models", response_model= ModelResponse)
def list_models(request: Request) -> ModelResponse:
    orchestrator = get_orchestrator(request)
    installed, on_cpu = read_models(orchestrator)

    models = [
        InstalledModelRead(
            name= model.name,
            size_bytes= model.size_bytes,
            fits_in_vram= model.name not in on_cpu,
        )
        for model in installed
    ]

    if orchestrator is None:
        return ModelResponse(current= None, models_dir= None, models= models)

    return ModelResponse(
        current= orchestrator.current_llm_model(),
        models_dir= orchestrator.current_models_dir(),
        models= models,
    )

@router.post("/models/current", status_code= status.HTTP_204_NO_CONTENT)
def select_model(body: ModelSelect, request: Request, db: Session = Depends(get_db)) -> Response:
    orchestrator = get_orchestrator(request)
    installed, on_cpu = read_models(orchestrator)

    if body.name not in [model.name for model in installed]:
        raise ModelNotInstalled(body.name)

    settings_repository.save_llm_model(db, body.name)
    orchestrator.select_llm_model(body.name)

    return Response(status_code= status.HTTP_204_NO_CONTENT)

@router.post("/models/folder", status_code= status.HTTP_204_NO_CONTENT)
def select_models_dir(body: FolderSelect, request: Request, db: Session = Depends(get_db)) -> Response:
    if not is_ollama_models_dir(body.path):
        raise ModelDirInvalid(body.path)

    settings_repository.save_models_dir(db, body.path)

    orchestrator = get_orchestrator(request)
    if orchestrator is not None:
        orchestrator.set_models_dir(body.path)

    return Response(status_code= status.HTTP_204_NO_CONTENT)