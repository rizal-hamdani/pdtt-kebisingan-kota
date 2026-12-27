"""Koneksi MongoDB, validator skema, dan indeks."""
import os

from dotenv import load_dotenv
from pymongo import ASCENDING, DESCENDING, MongoClient
from pymongo.database import Database

load_dotenv()

LOG_TTL_SECONDS = 30 * 24 * 60 * 60  # log dihapus otomatis setelah 30 hari

SOURCES = ["urbansound8k", "field", "upload", "dummy"]
MODEL_NAMES = ["random_forest", "svm", "cnn", "stub"]  # "stub" = prediksi palsu sebelum model asli ada

RECORDINGS_VALIDATOR = {
    "$jsonSchema": {
        "bsonType": "object",
        "required": [
            "filename",
            "source",
            "duration_s",
            "predicted_class",
            "confidence",
            "model_name",
            "created_at",
        ],
        "properties": {
            "filename": {"bsonType": "string", "minLength": 1},
            "source": {"enum": SOURCES},
            "duration_s": {"bsonType": ["double", "int"], "minimum": 0},
            "sample_rate": {"bsonType": "int", "minimum": 1},
            "file_size_bytes": {"bsonType": ["int", "long"], "minimum": 0},
            "true_label": {"bsonType": ["string", "null"]},
            "predicted_class": {"bsonType": "string", "minLength": 1},
            "confidence": {"bsonType": ["double", "int"], "minimum": 0, "maximum": 1},
            "probabilities": {"bsonType": "object"},
            "model_name": {"enum": MODEL_NAMES},
            "model_version": {"bsonType": "string"},
            "processing_time_ms": {"bsonType": ["double", "int"], "minimum": 0},
            "location": {
                "bsonType": "object",
                "properties": {"name": {"bsonType": "string"}, "key": {"bsonType": "string"}},
            },
            "level_db": {"bsonType": ["double", "int"], "minimum": 0, "maximum": 140},
            "noise_limit_db": {"bsonType": ["double", "int"]},
            "status": {"enum": ["normal", "bising"]},
            "recorded_at": {"bsonType": "date"},
            "created_at": {"bsonType": "date"},
        },
    }
}

MODELS_VALIDATOR = {
    "$jsonSchema": {
        "bsonType": "object",
        "required": ["name", "version", "classes", "is_active", "created_at"],
        "properties": {
            "name": {"enum": MODEL_NAMES},
            "version": {"bsonType": "string"},
            "classes": {"bsonType": "array", "items": {"bsonType": "string"}},
            "metrics": {"bsonType": "object"},
            "train_time_s": {"bsonType": ["double", "int"], "minimum": 0},
            "inference_time_ms": {"bsonType": ["double", "int"], "minimum": 0},
            "is_active": {"bsonType": "bool"},
            "created_at": {"bsonType": "date"},
        },
    }
}

LOGS_VALIDATOR = {
    "$jsonSchema": {
        "bsonType": "object",
        "required": ["method", "path", "status_code", "created_at"],
        "properties": {
            "method": {"bsonType": "string"},
            "path": {"bsonType": "string"},
            "status_code": {"bsonType": "int"},
            "duration_ms": {"bsonType": ["double", "int"]},
            "client_ip": {"bsonType": "string"},
            "error": {"bsonType": "string"},
            "created_at": {"bsonType": "date"},
        },
    }
}

_client = None


def get_client() -> MongoClient:
    global _client
    if _client is None:
        uri = os.getenv("MONGODB_URI", "mongodb://localhost:27017")
        _client = MongoClient(uri, serverSelectionTimeoutMS=5000, tz_aware=True)
    return _client


def get_db() -> Database:
    return get_client()[os.getenv("MONGODB_DB", "kebisingan_kota")]


def _ensure_collection(db: Database, name: str, validator: dict) -> None:
    """Buat koleksi dengan validator; jika sudah ada, perbarui validatornya."""
    if name in db.list_collection_names():
        db.command("collMod", name, validator=validator, validationLevel="strict")
    else:
        db.create_collection(name, validator=validator)


def init_db(db: Database = None) -> Database:
    """Buat koleksi, validator, dan indeks. Aman dijalankan berulang kali."""
    db = db if db is not None else get_db()

    _ensure_collection(db, "recordings", RECORDINGS_VALIDATOR)
    _ensure_collection(db, "models", MODELS_VALIDATOR)
    _ensure_collection(db, "request_logs", LOGS_VALIDATOR)

    db.recordings.create_index([("created_at", DESCENDING)], name="idx_created_at")
    db.recordings.create_index(
        [("predicted_class", ASCENDING), ("created_at", DESCENDING)],
        name="idx_class_created_at",
    )
    db.recordings.create_index([("source", ASCENDING)], name="idx_source")
    db.recordings.create_index(
        [("location.key", ASCENDING), ("created_at", DESCENDING)], name="idx_location_created_at"
    )

    db.models.create_index(
        [("name", ASCENDING), ("version", ASCENDING)], unique=True, name="uq_name_version"
    )

    db.request_logs.create_index(
        [("created_at", ASCENDING)],
        expireAfterSeconds=LOG_TTL_SECONDS,
        name="ttl_created_at",
    )
    return db
