"""Endpoint: POST /predict, GET /recordings, GET /stats, GET /health."""
import time
from datetime import datetime, timezone
from typing import Literal, Optional

from fastapi import APIRouter, File, Form, HTTPException, Query, Request, Security, UploadFile
from fastapi.security import APIKeyHeader
from fastapi.concurrency import run_in_threadpool

from api import pipelines
from api.deps import db_of
from api.features import AudioDecodeError, load_audio
from api.predictor import get_predictor
from api.schemas import PredictResponse, RecordingsPage
from api.validation import check_extension, read_limited

router = APIRouter()

# Hanya untuk dokumentasi: memunculkan tombol Authorize di /docs.
# Pengecekan kunci yang sebenarnya dilakukan oleh ApiKeyMiddleware.
docs_api_key = Security(APIKeyHeader(name="X-API-Key", auto_error=False))


def _predict_and_store(db, data: bytes, filename: str, true_label, location_name) -> dict:
    """Bagian berat (decode, ekstraksi fitur, prediksi, simpan). Dijalankan di threadpool."""
    start = time.perf_counter()
    try:
        y, sr, duration = load_audio(data)
    except AudioDecodeError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    predictor = get_predictor()
    result = predictor.predict(y, sr, data)
    elapsed_ms = round((time.perf_counter() - start) * 1000, 2)

    doc = {
        "filename": filename,
        "source": "upload",
        "duration_s": float(duration),
        "sample_rate": int(sr),
        "file_size_bytes": len(data),
        "predicted_class": result["predicted_class"],
        "confidence": result["confidence"],
        "probabilities": result["probabilities"],
        "model_name": predictor.name,
        "model_version": predictor.version,
        "processing_time_ms": float(elapsed_ms),
        "created_at": datetime.now(timezone.utc),
    }
    if true_label:
        doc["true_label"] = true_label
    if location_name:
        doc["location"] = {"name": location_name}

    inserted = db.recordings.insert_one(doc)
    doc["id"] = str(inserted.inserted_id)
    doc.pop("_id", None)
    return doc


@router.post("/predict", response_model=PredictResponse, dependencies=[docs_api_key])
async def predict(
    request: Request,
    file: UploadFile = File(..., description="File audio .wav/.mp3/.flac"),
    true_label: Optional[str] = Form(None, description="Label asli (opsional, untuk data berlabel)"),
    location_name: Optional[str] = Form(None, description="Nama lokasi rekaman (opsional)"),
):
    filename = check_extension(file.filename)
    data = await read_limited(file)
    return await run_in_threadpool(
        _predict_and_store,
        db_of(request.app),
        data,
        filename,
        (true_label or "").strip() or None,
        (location_name or "").strip() or None,
    )


@router.get("/recordings", response_model=RecordingsPage, dependencies=[docs_api_key])
async def list_recordings(
    request: Request,
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    predicted_class: Optional[str] = Query(None, alias="class", description="Filter kelas prediksi"),
    source: Optional[Literal["urbansound8k", "field", "upload", "dummy"]] = None,
):
    db = db_of(request.app)
    query = {}
    if predicted_class:
        query["predicted_class"] = predicted_class
    if source:
        query["source"] = source

    def fetch():
        total = db.recordings.count_documents(query)
        cursor = (
            db.recordings.find(query)
            .sort([("created_at", -1), ("_id", -1)])
            .skip((page - 1) * limit)
            .limit(limit)
        )
        items = []
        for d in cursor:
            d["id"] = str(d.pop("_id"))
            items.append(d)
        return total, items

    total, items = await run_in_threadpool(fetch)
    return {"page": page, "limit": limit, "total": total, "items": items}


@router.get("/stats", dependencies=[docs_api_key])
async def stats(request: Request, days: int = Query(30, ge=1, le=365, description="Rentang untuk per_day")):
    db = db_of(request.app)

    def compute():
        o = pipelines.overview(db)
        return {
            "total_recordings": o["total"],
            "avg_confidence": o["avg_confidence"],
            "avg_processing_time_ms": o["avg_processing_time_ms"],
            "per_class": pipelines.per_class(db),
            "per_day": pipelines.per_day(db, days),
            "per_model": pipelines.per_model(db),
        }

    return await run_in_threadpool(compute)


@router.get("/health")
async def health(request: Request):
    db = db_of(request.app)

    def ping():
        try:
            db.command("ping")
            return "ok"
        except Exception:  # noqa: BLE001
            return "error"

    predictor = get_predictor()
    return {
        "status": "ok",
        "database": await run_in_threadpool(ping),
        "model": predictor.name,
        "model_version": predictor.version,
    }
