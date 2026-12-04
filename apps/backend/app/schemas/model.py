from typing import Annotated

from pydantic import BaseModel, StringConstraints

ModelName = Annotated[str, StringConstraints(strip_whitespace= True, min_length= 1)]

class InstalledModelRead(BaseModel):
    name: str
    size_bytes: int
    fits_in_vram: bool

class ModelResponse(BaseModel):
    current: str | None
    models_dir: str | None
    models: list[InstalledModelRead]

class ModelSelect(BaseModel):
    name: ModelName

class FolderSelect(BaseModel):
    path: ModelName