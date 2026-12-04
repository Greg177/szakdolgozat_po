import logging

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.exceptions import AppError
from app.schemas.error import ErrorCode, ErrorDetail, ErrorResponse

logger = logging.getLogger(__name__)

HTTP_STATUS_ERROR_CODES: dict[int, ErrorCode] = {
    status.HTTP_404_NOT_FOUND: ErrorCode.NOT_FOUND
}

VALIDATION_ERROR_MESSAGE = "Request validation failed"
INTERNAL_ERROR_MESSAGE = "Internal server error"

def build_error_response(status_code: int, code: ErrorCode, message: str) -> JSONResponse:
    payload = ErrorResponse(error = ErrorDetail(code = code, message = message))
    return JSONResponse(status_code = status_code, content = payload.model_dump(mode = "json"))

def summarize_validation_error(exc: RequestValidationError) -> str:
    errors = exc.errors()
    if not errors:
        return VALIDATION_ERROR_MESSAGE
    first = errors[0]
    location = ".".join(str(part) for part in first["loc"])
    return f"{location}: {first['msg']}"

async def handle_app_error(request: Request, exc: AppError) -> JSONResponse:
    logger.warning("%s %s - %s: %s", request.method, request.url.path, exc.code.value, exc.message)
    return build_error_response(exc.status_code, exc.code, exc.message)

async def handle_http_exception(request: Request, exc: StarletteHTTPException) -> JSONResponse:
    code = HTTP_STATUS_ERROR_CODES.get(exc.status_code, ErrorCode.HTTP_ERROR)
    logger.warning("%s %s - %s: %s", request.method, request.url.path, exc.status_code, exc.detail)
    return build_error_response(exc.status_code, code, str(exc.detail))

async def handle_validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
    logger.warning("%s %s - validation failed: %s", request.method, request.url.path, exc.errors())
    return build_error_response(
        status.HTTP_422_UNPROCESSABLE_CONTENT, ErrorCode.VALIDATION_ERROR, summarize_validation_error(exc)
    )

async def handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
    logger.exception("%s %s - unhandled exception", request.method, request.url.path)
    return build_error_response(
        status.HTTP_500_INTERNAL_SERVER_ERROR, ErrorCode.INTERNAL_ERROR, INTERNAL_ERROR_MESSAGE
    )

def register_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(AppError, handle_app_error)
    app.add_exception_handler(StarletteHTTPException, handle_http_exception)
    app.add_exception_handler(RequestValidationError, handle_validation_error)
    app.add_exception_handler(Exception, handle_unexpected_error)