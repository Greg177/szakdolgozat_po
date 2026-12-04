from enum import Enum

from pydantic import BaseModel

class ErrorCode(str, Enum):
    SESSION_NOT_FOUND = "SESSION_NOT_FOUND"
    NOT_FOUND = "NOT_FOUND"
    VALIDATION_ERROR = "VALIDATION_ERROR"
    INTERNAL_ERROR = "INTERNAL_ERROR"
    HTTP_ERROR = "HTTP_ERROR"

class ErrorDetail(BaseModel):
    code: ErrorCode
    message: str

class ErrorResponse(BaseModel):
    error: ErrorDetail