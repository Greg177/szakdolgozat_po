from typing import Any

from fastapi import status

from app.schemas.error import ErrorResponse

NOT_FOUND_RESPONSE: dict[int | str, dict[str, Any]] = {
    status.HTTP_404_NOT_FOUND: {"model": ErrorResponse, "description": "Resource not found"}
}