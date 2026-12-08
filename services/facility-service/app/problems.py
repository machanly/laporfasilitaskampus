"""Helper Problem Details (RFC 9457) dan correlation ID.

Berkas ini sengaja disalin di tiap service supaya service tetap berdiri sendiri.
"""
import logging
import time
import uuid
from http import HTTPStatus

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.observability import correlation_id_var

log = logging.getLogger("problems")
access_log = logging.getLogger("access")

ERROR_BASE = "https://laporfasilitas.local/errors/"
MEDIA_TYPE = "application/problem+json"


class ProblemError(Exception):
    """Error aplikasi yang dibalas sebagai Problem Details. Kode error ada di docs/errors.md."""

    def __init__(self, status: int, code: str, title: str, detail: str | None = None, headers: dict | None = None):
        super().__init__(title)
        self.status, self.code, self.title = status, code, title
        self.detail, self.headers = detail, headers


def problem_response(request: Request, status: int, code: str, title: str,
                     detail: str | None = None, headers: dict | None = None, **extra) -> JSONResponse:
    body = {"type": ERROR_BASE + code, "title": title, "status": status, "code": code,
            "instance": request.url.path}
    if detail:
        body["detail"] = detail
    cid = getattr(request.state, "correlation_id", None)
    if cid:
        body["correlation_id"] = cid
    body.update(extra)
    return JSONResponse(body, status_code=status, media_type=MEDIA_TYPE, headers=headers)


def install(app: FastAPI) -> None:
    @app.middleware("http")
    async def correlation_id_middleware(request: Request, call_next):
        cid = request.headers.get("X-Correlation-ID") or str(uuid.uuid4())
        request.state.correlation_id = cid
        token = correlation_id_var.set(cid)
        started = time.perf_counter()
        try:
            response = await call_next(request)
            response.headers["X-Correlation-ID"] = cid
            if request.url.path != "/health":
                access_log.info(
                    "request selesai",
                    extra={"fields": {"method": request.method, "path": request.url.path,
                                      "status": response.status_code,
                                      "duration_ms": round((time.perf_counter() - started) * 1000, 1)}},
                )
            return response
        finally:
            correlation_id_var.reset(token)

    @app.exception_handler(ProblemError)
    async def handle_problem(request: Request, exc: ProblemError):
        return problem_response(request, exc.status, exc.code, exc.title, exc.detail, exc.headers)

    @app.exception_handler(StarletteHTTPException)
    async def handle_http(request: Request, exc: StarletteHTTPException):
        try:
            title = HTTPStatus(exc.status_code).phrase
        except ValueError:
            title = "Error"
        detail = exc.detail if isinstance(exc.detail, str) and exc.detail != title else None
        return problem_response(request, exc.status_code, f"ERR-HTTP-{exc.status_code}", title, detail,
                                headers=getattr(exc, "headers", None))

    @app.exception_handler(RequestValidationError)
    async def handle_validation(request: Request, exc: RequestValidationError):
        errors = [{"field": ".".join(str(p) for p in e["loc"]), "message": e["msg"]} for e in exc.errors()]
        return problem_response(request, 422, "ERR-VAL-001", "Data permintaan tidak valid",
                                "Periksa daftar pada field 'errors'.", errors=errors)

    @app.exception_handler(Exception)
    async def handle_unexpected(request: Request, exc: Exception):
        correlation_id_var.set(getattr(request.state, "correlation_id", None))
        log.exception("error tak terduga")
        return problem_response(request, 500, "ERR-GEN-500", "Kesalahan internal server")
