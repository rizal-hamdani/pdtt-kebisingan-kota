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
                "avg_level_db": {"$avg": "$level_db"},
                "bising_count": {"$sum": {"$cond": [{"$eq": ["$status", "bising"]}, 1, 0]}},
            }
        },
        {"$project": {"_id": 0}},
    ]
    result = list(db.recordings.aggregate(pipeline))
    if not result:
        return {
            "total": 0,
            "avg_confidence": None,
            "avg_processing_time_ms": None,
            "avg_level_db": None,
            "bising_count": 0,
        }
    return _round_fields(result, avg_confidence=4, avg_processing_time_ms=2, avg_level_db=1)[0]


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


MIN_HOUR_SAMPLES = 3  # minimal rekaman per jam agar layak dipilih sebagai "jam paling bising"

# Waktu kejadian: waktu rekam bila diisi, jika tidak waktu data disimpan.
_EVENT_TIME = {"$ifNull": ["$recorded_at", "$created_at"]}
_HAS_LOCATION_AND_LEVEL = {"$match": {"location.name": {"$exists": True}, "level_db": {"$exists": True}}}


def per_location(db: Database, tz_name: str = "Asia/Makassar") -> List[dict]:
    """Ringkasan per lokasi: rata-rata dB, persen bising, sumber dominan, dan jam paling bising.

    Jam dihitung dalam zona waktu `tz_name` (bukan UTC) agar sesuai jam setempat.
    Hanya rekaman yang punya lokasi dan level dB yang dihitung.
    """
    summary = db.recordings.aggregate(
        [
            _HAS_LOCATION_AND_LEVEL,
            {
                "$group": {
                    "_id": "$location.name",
                    "count": {"$sum": 1},
                    "avg_level_db": {"$avg": "$level_db"},
                    "max_level_db": {"$max": "$level_db"},
                    "bising_count": {"$sum": {"$cond": [{"$eq": ["$status", "bising"]}, 1, 0]}},
                }
            },
        ]
    )
    by_class = db.recordings.aggregate(
        [
            _HAS_LOCATION_AND_LEVEL,
            {"$group": {"_id": {"loc": "$location.name", "cls": "$predicted_class"}, "count": {"$sum": 1}}},
        ]
    )
    by_hour = db.recordings.aggregate(
        [
            _HAS_LOCATION_AND_LEVEL,
            {
                "$group": {
                    "_id": {"loc": "$location.name", "hour": {"$hour": {"date": _EVENT_TIME, "timezone": tz_name}}},
                    "count": {"$sum": 1},
                    "avg_level_db": {"$avg": "$level_db"},
                }
            },
        ]
    )

    result = {}
    for row in summary:
        result[row["_id"]] = {
            "location": row["_id"],
            "count": row["count"],
            "avg_level_db": round(row["avg_level_db"], 1),
            "max_level_db": round(row["max_level_db"], 1),
            "pct_bising": round(100 * row["bising_count"] / row["count"], 1),
            "class_counts": {},
            "hourly": [],
        }
    for row in by_class:
        result[row["_id"]["loc"]]["class_counts"][row["_id"]["cls"]] = row["count"]
    for row in by_hour:
        result[row["_id"]["loc"]]["hourly"].append(
            {"hour": row["_id"]["hour"], "count": row["count"], "avg_level_db": round(row["avg_level_db"], 1)}
        )

    for loc in result.values():
        counts = loc["class_counts"]
        # Sumber dominan: terbanyak; jika seri, urut abjad agar hasil tetap.
        loc["dominant_class"] = min(counts, key=lambda c: (-counts[c], c)) if counts else None
        loc["hourly"].sort(key=lambda h: h["hour"])
        # Jam paling bising: rata-rata dB tertinggi, hanya dari jam dengan sampel cukup (rata-rata dari
        # 1-2 rekaman mudah melonjak). Jika tak ada jam yang cukup, pakai semua jam. Seri: sampel lebih
        # banyak, lalu jam lebih awal.
        candidates = [h for h in loc["hourly"] if h["count"] >= MIN_HOUR_SAMPLES] or loc["hourly"]
        best = min(candidates, key=lambda h: (-h["avg_level_db"], -h["count"], h["hour"])) if candidates else None
        loc["noisiest_hour"] = best["hour"] if best else None
        loc["noisiest_hour_count"] = best["count"] if best else 0
    return sorted(result.values(), key=lambda x: (-x["avg_level_db"], x["location"]))
