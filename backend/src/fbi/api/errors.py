"""Error responses that say what went wrong without saying what is inside.

A 500 never carries a traceback, a SQL fragment or a connection string: it
carries a request id, and the full error goes to the structured log under the
same id.
"""

from __future__ import annotations

import uuid

import psycopg.errors
import structlog
from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from fbi.api.limits import BodyTooLargeError
from fbi.api.problem import ApiError
from fbi.auth.passwords import HashingBusyError
from fbi.auth.service import AuthError

__all__ = ["ApiError", "install", "request_id"]

log = structlog.get_logger("api")


def body(code: str, message: str, request_id: str, **extra: object) -> dict[str, object]:
    error: dict[str, object] = {"code": code, "message": message, **extra}
    return {"status": "error", "error": error, "request_id": request_id}




STATUS_CODES = {400: "bad_request", 401: "unauthenticated", 403: "forbidden", 404: "not_found", 409: "conflict",
                422: "invalid", 429: "rate_limited", 503: "unavailable"}


HASHING_BUSY_RETRY_S = 5
"""What a sign-in refused for want of an Argon2 slot is told to wait (passwords.HashingBusyError)."""


def request_id(request: Request) -> str:
    rid = getattr(request.state, "request_id", None)
    return rid if isinstance(rid, str) else uuid.uuid4().hex[:12]


def install(app: FastAPI) -> None:
    @app.exception_handler(HTTPException)
    async def _http(request: Request, exc: HTTPException) -> JSONResponse:
        code = STATUS_CODES.get(exc.status_code, "error")
        return JSONResponse(body(code, str(exc.detail), request_id(request)), status_code=exc.status_code)

    @app.exception_handler(ApiError)
    async def _api(request: Request, exc: ApiError) -> JSONResponse:
        return JSONResponse(body(exc.code, exc.message, request_id(request)), status_code=exc.status,
                            headers=exc.headers)

    @app.exception_handler(AuthError)
    async def _auth(request: Request, exc: AuthError) -> JSONResponse:
        headers = {"retry-after": str(exc.retry_after)} if exc.retry_after else {}
        extra: dict[str, object] = {"problems": exc.problems} if exc.problems else {}
        extra.update(exc.extra)
        if exc.retry_after:
            extra["retry_after"] = exc.retry_after
        return JSONResponse(body(exc.code, exc.code.replace("_", " "), request_id(request), **extra),
                            status_code=exc.status, headers=headers)

    @app.exception_handler(HashingBusyError)
    async def _hashing_busy(request: Request, exc: HashingBusyError) -> JSONResponse:
        # Every Argon2 slot of this process is taken (SEG-009, H-AUT-01): nothing was verified or counted.
        return JSONResponse(body("rate_limited", "too many requests", request_id(request)), status_code=429,
                            headers={"retry-after": str(HASHING_BUSY_RETRY_S)})

    @app.exception_handler(BodyTooLargeError)
    async def _too_large(request: Request, exc: BodyTooLargeError) -> JSONResponse:
        return JSONResponse(body("payload_too_large", "request body too large", request_id(request)),
                            status_code=413, headers={"connection": "close"})

    @app.exception_handler(RequestValidationError)
    async def _invalid(request: Request, exc: RequestValidationError) -> JSONResponse:
        # Field locations and messages only - never the submitted values.
        problems = "; ".join(
            f"{'.'.join(str(p) for p in e.get('loc', ()) if p != 'query')}: {e.get('msg', 'invalid')}"
            for e in exc.errors()
        )
        return JSONResponse(body("invalid", problems or "invalid request", request_id(request)), status_code=422)

    @app.exception_handler(psycopg.errors.DataError)
    async def _out_of_range(request: Request, exc: psycopg.errors.DataError) -> JSONResponse:
        """BE-018: a value the column cannot hold (a number past 9223372036854775807, a text with a NUL byte) is the caller's mistake, not ours.

        Schemathesis found it on eleven GET endpoints (numbers) and on match-memory (a NUL byte in a text filter): the query validated, the database refused it, the answer was a 500.
        Logged as a warning with the path, so a real overflow inside the service would still show in the log."""
        rid = request_id(request)
        log.warning("api.value_refused_by_database", request_id=rid, path=request.url.path)
        return JSONResponse(body("invalid", "a value is outside what this field accepts", rid), status_code=422)

    @app.exception_handler(OverflowError)
    async def _out_of_the_calendar(request: Request, exc: OverflowError) -> JSONResponse:
        """SEG-046: the first and the last day that Python knows are valid dates, and one day before or after them is not a date. Whoever asks for them is
        told so. Any other number that overflows is a fault of ours, and stays one."""
        if str(exc) != "date value out of range":
            raise exc
        rid = request_id(request)
        log.warning("api.date_out_of_the_calendar", request_id=rid, path=request.url.path)
        return JSONResponse(body("invalid", "a date is outside what this field accepts", rid), status_code=422)

    @app.exception_handler(Exception)
    async def _unhandled(request: Request, exc: Exception) -> JSONResponse:
        rid = request_id(request)
        log.error("api.unhandled", request_id=rid, path=request.url.path, error=exc.__class__.__name__)
        return JSONResponse(body("internal", "internal error; see the server log for this request id", rid),
                            status_code=500)
