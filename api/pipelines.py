"""Pipeline agregasi untuk endpoint /stats dan dashboard."""
from datetime import datetime, timedelta, timezone
from typing import List

from pymongo.database import Database


def _round_fields(rows, **digits) -> List[dict]:
    """Bulatkan field numerik di Python (kompatibel dengan semua versi MongoDB)."""
    out = []
    for row in rows:
        for field, n in digits.items():
            if row.get(field) is not None:
                row[field] = round(row[field], n)
        out.append(row)
    return out


def overview(db: Database) -> dict:
    """Total rekaman, rata-rata confidence, dan rata-rata waktu proses."""
    pipeline = [
        {
            "$group": {
                "_id": None,
                "total": {"$sum": 1},
                "avg_confidence": {"$avg": "$confidence"},
                "avg_processing_time_ms": {"$avg": "$processing_time_ms"},
            }
        },
        {"$project": {"_id": 0}},
    ]
    result = list(db.recordings.aggregate(pipeline))
    if not result:
        return {"total": 0, "avg_confidence": None, "avg_processing_time_ms": None}
    return _round_fields(result, avg_confidence=4, avg_processing_time_ms=2)[0]


def per_class(db: Database) -> List[dict]:
    """Jumlah rekaman dan rata-rata confidence per kelas prediksi."""
    pipeline = [
        {
            "$group": {
                "_id": "$predicted_class",
                "count": {"$sum": 1},
                "avg_confidence": {"$avg": "$confidence"},
            }
        },
        {"$sort": {"count": -1, "_id": 1}},
        {
            "$project": {
                "_id": 0,
                "class": "$_id",
                "count": 1,
                "avg_confidence": 1,
            }
        },
    ]
    return _round_fields(db.recordings.aggregate(pipeline), avg_confidence=4)


def per_day(db: Database, days: int = 30) -> List[dict]:
    """Jumlah rekaman per hari untuk `days` hari terakhir."""
    since = datetime.now(timezone.utc) - timedelta(days=days)
    pipeline = [
        {"$match": {"created_at": {"$gte": since}}},
        {
            "$group": {
                "_id": {"$dateToString": {"format": "%Y-%m-%d", "date": "$created_at"}},
                "count": {"$sum": 1},
            }
        },
        {"$sort": {"_id": 1}},
        {"$project": {"_id": 0, "date": "$_id", "count": 1}},
    ]
    return list(db.recordings.aggregate(pipeline))


def per_model(db: Database) -> List[dict]:
    """Perbandingan jumlah prediksi, confidence, dan waktu proses tiap model."""
    pipeline = [
        {
            "$group": {
                "_id": "$model_name",
                "count": {"$sum": 1},
                "avg_confidence": {"$avg": "$confidence"},
                "avg_processing_time_ms": {"$avg": "$processing_time_ms"},
            }
        },
        {"$sort": {"count": -1, "_id": 1}},
        {
            "$project": {
                "_id": 0,
                "model": "$_id",
                "count": 1,
                "avg_confidence": 1,
                "avg_processing_time_ms": 1,
            }
        },
    ]
    return _round_fields(db.recordings.aggregate(pipeline), avg_confidence=4, avg_processing_time_ms=2)


def confusion_pairs(db: Database) -> List[dict]:
    """Pasangan (label asli, prediksi) untuk rekaman berlabel, bahan matriks konfusi."""
    pipeline = [
        {"$match": {"true_label": {"$ne": None, "$exists": True}}},
        {
            "$group": {
                "_id": {"true": "$true_label", "pred": "$predicted_class"},
                "count": {"$sum": 1},
            }
        },
        {"$sort": {"_id.true": 1, "_id.pred": 1}},
        {
            "$project": {
                "_id": 0,
                "true_label": "$_id.true",
                "predicted_class": "$_id.pred",
                "count": 1,
            }
        },
    ]
    return list(db.recordings.aggregate(pipeline))
