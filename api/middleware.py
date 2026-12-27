"""Middleware: autentikasi API key dan pencatatan log permintaan."""
import hmac
import logging
import time
from datetime import datetime, timezone

from fastapi.concurrency import run_in_threadpool
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

from api import config
from api.deps import db_of

log = logging.getLogger("api.middleware")

PUBLIC_PATHS = {"/", "/health", "/docs", "/redoc", "/openapi.json"}
FRONTEND_PREFIX = "/app"  # berkas antarmuka (HTML/JS/CSS) bersifat publik; datanya tetap lewat API ber-key


def is_public(path: str) -> bool:
    return path in PUBLIC_PATHS or path == FRONTEND_PREFIX or path.startswith(FRONTEND_PREFIX + "/")


def is_public_static(path: str) -> bool:
    """Permintaan berkas antarmuka tidak dicatat agar request_logs tidak penuh."""
    return path == FRONTEND_PREFIX or path.startswith(FRONTEND_PREFIX + "/")


class ApiKeyMiddleware(BaseHTTPMiddleware):
    """Tolak permintaan tanpa header X-API-Key yang benar (kecuali jalur publik)."""

    async def dispatch(self, request, call_next):
        if request.method == "OPTIONS" or is_public(request.url.path):
            return await call_next(request)

        expected = config.api_key()
        if not expected:
            return JSONResponse(
                {"detail": "API_KEY belum dikonfigurasi di server"}, status_code=500
            )
        given = request.headers.get("x-api-key", "")
        if not hmac.compare_digest(given.encode(), expected.encode()):
            return JSONResponse({"detail": "API key tidak valid"}, status_code=401)
        return await call_next(request)


class RequestLogMiddleware:
    """Catat tiap permintaan ke koleksi request_logs.

    Ditulis sebagai middleware ASGI murni agar log disimpan SETELAH respons terkirim:
    klien tidak menunggu database, dan kegagalan mencatat tidak mengganggu respons.
    """

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)

        start = time.perf_counter()
        status = {"code": 500}
        error = None

        async def send_wrapper(message):
            if message["type"] == "http.response.start":
                status["code"] = message["status"]
            await send(message)

        try:
            await self.app(scope, receive, send_wrapper)
        except Exception as exc:  # noqa: BLE001 - dicatat lalu dilempar ulang
            error = f"{type(exc).__name__}: {exc}"
            raise
        finally:
            if scope["method"] != "OPTIONS" and not is_public_static(scope["path"]):
                client = scope.get("client")
                doc = {
                    "method": scope["method"],
                    "path": scope["path"],
                    "status_code": int(status["code"]),
                    "duration_ms": round((time.perf_counter() - start) * 1000, 2),
                    "client_ip": client[0] if client else "",
                    "created_at": datetime.now(timezone.utc),
                }
                if error:
                    doc["error"] = error[:500]
                try:
                    await run_in_threadpool(db_of(scope["app"]).request_logs.insert_one, doc)
                except Exception:  # noqa: BLE001
                    log.warning("Gagal menulis request_logs", exc_info=True)
