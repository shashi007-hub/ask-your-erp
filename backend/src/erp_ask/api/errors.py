"""The one place where errors become HTTP responses: {"error": {code, message, request_id}}."""

import structlog
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from erp_ask.domain.errors import DomainError

STATUS_BY_CODE: dict[str, int] = {
    "validation_error": 400,
    "unauthenticated": 401,
    "budget_exceeded": 402,
    "csrf_failed": 403,
    "not_found": 404,
    "index_not_ready": 409,
    "index_job_running": 409,
    "payload_too_large": 413,
    "forbidden": 403,
    "unsafe_sql": 422,
    "rate_limited": 429,
    "internal_error": 500,
    "llm_unavailable": 502,
    "query_timeout": 504,
}

log = structlog.get_logger(__name__)


def error_response(code: str, message: str, status: int | None = None) -> JSONResponse:
    request_id = structlog.contextvars.get_contextvars().get("request_id")
    body = {"error": {"code": code, "message": message, "request_id": request_id}}
    return JSONResponse(body, status_code=status or STATUS_BY_CODE.get(code, 500))


async def _domain(_: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, DomainError)
    return error_response(exc.code, exc.message)


async def _validation(_: Request, exc: Exception) -> JSONResponse:
    return error_response("validation_error", "The request body is not valid.")


async def _http(_: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, HTTPException)
    code = "not_found" if exc.status_code == 404 else "http_error"
    return error_response(code, str(exc.detail), exc.status_code)


async def _unexpected(_: Request, exc: Exception) -> JSONResponse:
    log.exception("unhandled_error", error_type=type(exc).__name__)
    return error_response("internal_error", "Something went wrong.")


def install_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(DomainError, _domain)
    app.add_exception_handler(RequestValidationError, _validation)
    app.add_exception_handler(HTTPException, _http)
    app.add_exception_handler(Exception, _unexpected)
