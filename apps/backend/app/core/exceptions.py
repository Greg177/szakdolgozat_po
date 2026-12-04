from uuid import UUID

from fastapi import status

from app.schemas.error import ErrorCode

class AppError(Exception):
    status_code: int = status.HTTP_500_INTERNAL_SERVER_ERROR
    code: ErrorCode = ErrorCode.INTERNAL_ERROR

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message

class SessionNotFound(AppError):
    status_code = status.HTTP_404_NOT_FOUND
    code: ErrorCode = ErrorCode.SESSION_NOT_FOUND

    def __init__(self, session_id: UUID) -> None:
        super().__init__(f"Session {session_id} not found")

class ModelNotInstalled(AppError):
    status_code= status.HTTP_422_UNPROCESSABLE_CONTENT
    code: ErrorCode= ErrorCode.VALIDATION_ERROR

    def __init__(self, name: str) -> None:
        super().__init__(f"Model {name} is not installed")

class ModelDirInvalid(AppError):
    status_code= status.HTTP_422_UNPROCESSABLE_CONTENT
    code: ErrorCode= ErrorCode.VALIDATION_ERROR

    def __init__(self, path: str) -> None:
        super().__init__(f"{path} is not an Ollama models folder")