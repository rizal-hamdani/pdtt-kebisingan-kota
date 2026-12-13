"""Titik masuk API: uvicorn api.main:app --reload"""
import logging
import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pymongo.errors import PyMongoError

from api import config
from api.middleware import ApiKeyMiddleware, RequestLogMiddleware
from api.routes import router

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("api")

DEFAULT_CORS = "http://localhost:3000,http://localhost:5173,http://localhost:5500,http://127.0.0.1:5500"


def create_app(db=None) -> FastAPI:
    """Buat aplikasi. `db` hanya diisi pada pengujian (database tiruan)."""
    app = FastAPI(title="API Klasifikasi Kebisingan Kota", version="0.1.0")
    if db is not None:
        app.state.db = db

    if config.api_key() in ("", config.DEFAULT_API_KEY):
        log.warning("API_KEY kosong atau masih nilai contoh. Ganti di .env sebelum dipakai bersama.")

    # Urutan: yang ditambahkan terakhir berada paling luar.
    # CORS paling luar (agar preflight browser lolos dan respons 401 tetap berheader CORS),
    # lalu pencatat log (agar 401 ikut tercatat), lalu pengecekan API key.
    app.add_middleware(ApiKeyMiddleware)
    app.add_middleware(RequestLogMiddleware)
    origins = [o.strip() for o in os.getenv("CORS_ORIGINS", DEFAULT_CORS).split(",") if o.strip()]
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["X-API-Key", "Content-Type"],
    )

    app.include_router(router)

    @app.exception_handler(PyMongoError)
    async def database_error(request, exc):
        log.error("Galat database: %s", exc)
        return JSONResponse({"detail": "Database tidak dapat dihubungi. Coba lagi nanti."}, status_code=503)

    @app.get("/")
    def root():
        return {"status": "ok", "message": "API klasifikasi kebisingan kota berjalan"}

    return app


app = create_app()
