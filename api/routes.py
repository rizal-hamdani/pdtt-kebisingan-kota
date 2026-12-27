"""Endpoint: POST /predict, GET /recordings, GET /stats, GET /health."""
import time
from datetime import datetime, timezone
from typing import Literal, Optional

from fastapi import APIRouter, File, Form, HTTPException, Query, Request, Security, UploadFile
from fastapi.security import APIKeyHeader
from fastapi.concurrency import run_in_threadpool

from api import config, pipelines
from api.recommendations import recommend
from api.timeutil import parse_recorded_at
from api.deps import db_of
from api.features import AudioDecodeError, estimate_level_db, load_audio, noise_status
from api.predictor import get_predictor
from api.schemas import PredictResponse, RecordingsPage
from api.validation import check_extension, read_limited

router = APIRouter()

# Hanya untuk dokumentasi: memunculkan tombol Authorize di /docs.
# Pengecekan kunci yang sebenarnya dilakukan oleh ApiKeyMiddleware.
docs_api_key = Security(APIKeyHeader(name="X-API-Key", auto_error=False))


def _canonical_location(db, raw: str) -> dict:
    """Satukan penulisan lokasi: 'pasar  badung' dan 'Pasar Badung' dianggap satu lokasi."""
    name = " ".join(raw.split())[:100]
    key = name.casefold()
    existing = db.recordings.find_one({"location.key": key}, {"location.name": 1})
    if existing and existing.get("location", {}).get("name"):
        name = existing["location"]["name"]
    return {"name": name, "key": key}


def _predict_and_store(db, data: bytes, filename: str, true_label, location_name, recorded_at) -> dict:
    """Bagian berat (decode, ekstraksi fitur, prediksi, simpan). Dijalankan di threadpool."""
    start = time.perf_counter()
    predictor = get_predictor()
    if true_label and true_label not in predictor.classes:
        raise HTTPException(
            status_code=400,
            detail=f"true_label tidak dikenal. Pilih salah satu: {', '.join(predictor.classes)}",
        )
    try:
        y, sr, duration = load_audio(data)
    except AudioDecodeError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    result = predictor.predict(y, sr, data)
    level_db = round(estimate_level_db(y, sr), 1)
    limit_db = config.noise_limit_db()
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
        "level_db": float(level_db),
        "noise_limit_db": float(limit_db),
        "status": noise_status(level_db, limit_db),
        "created_at": datetime.now(timezone.utc),
    }
    if recorded_at:
        doc["recorded_at"] = recorded_at
    if true_label:
        doc["true_label"] = true_label
    if location_name:
        doc["location"] = _canonical_location(db, location_name)

    inserted = db.recordings.insert_one(doc)
    doc["id"] = str(inserted.inserted_id)
    doc["location_name"] = doc.get("location", {}).get("name")
    doc.pop("_id", None)
    return doc


@router.post("/predict", response_model=PredictResponse, dependencies=[docs_api_key])
async def predict(
    request: Request,
    file: UploadFile = File(..., description="File audio .wav/.mp3/.flac"),
    true_label: Optional[str] = Form(None, description="Label asli (opsional, untuk data berlabel)"),
    location_name: Optional[str] = Form(None, description="Nama lokasi rekaman, mis. Pasar Badung"),
    recorded_at: Optional[str] = Form(None, description="Waktu rekam, format ISO (mis. 2026-12-14T10:30), waktu setempat"),
):
    recorded_dt = parse_recorded_at(recorded_at)  # periksa dulu sebelum membaca file besar
    filename = check_extension(file.filename)
    data = await read_limited(file)
    return await run_in_threadpool(
        _predict_and_store,
        db_of(request.app),
        data,
        filename,
        (true_label or "").strip() or None,
        (location_name or "").strip() or None,
        recorded_dt,
    )


@router.get("/recordings", response_model=RecordingsPage, dependencies=[docs_api_key])
async def list_recordings(
    request: Request,
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    predicted_class: Optional[str] = Query(None, alias="class", description="Filter kelas prediksi"),
    source: Optional[Literal["urbansound8k", "field", "upload", "dummy"]] = None,
    location: Optional[str] = Query(None, description="Filter nama lokasi"),
    status: Optional[Literal["normal", "bising"]] = None,
):
    db = db_of(request.app)
    query = {}
    if predicted_class:
        query["predicted_class"] = predicted_class
    if source:
        query["source"] = source
    if location:
        query["location.key"] = " ".join(location.split()).casefold()
    if status:
        query["status"] = status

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
            d["location_name"] = (d.pop("location", None) or {}).get("name")
            for field in ("created_at", "recorded_at"):
                # BSON menyimpan waktu dalam UTC. Beri penanda zona agar klien tidak menganggapnya waktu lokal.
                if isinstance(d.get(field), datetime) and d[field].tzinfo is None:
                    d[field] = d[field].replace(tzinfo=timezone.utc)
            items.append(d)
        return total, items

    total, items = await run_in_threadpool(fetch)
    return {"page": page, "limit": limit, "total": total, "items": items}


@router.get("/stats", dependencies=[docs_api_key])
async def stats(request: Request, days: int = Query(30, ge=1, le=365, description="Rentang untuk per_day")):
    db = db_of(request.app)

    def compute():
        o = pipelines.overview(db)
        limit_db = config.noise_limit_db()
        locations = pipelines.per_location(db, config.timezone_name())
        for loc in locations:
            loc["recommendation"] = recommend(loc, limit_db)
        return {
            "total_recordings": o["total"],
            "avg_confidence": o["avg_confidence"],
            "avg_processing_time_ms": o["avg_processing_time_ms"],
            "avg_level_db": o["avg_level_db"],
            "bising_count": o["bising_count"],
            "noise_limit_db": limit_db,
            "timezone": config.timezone_name(),
            "per_class": pipelines.per_class(db),
            "per_day": pipelines.per_day(db, days),
            "per_model": pipelines.per_model(db),
            "per_location": locations,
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
        "classes": list(predictor.classes),
    }
