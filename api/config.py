"""Konfigurasi API dari variabel lingkungan (.env)."""
import os

from dotenv import load_dotenv

load_dotenv()

DEFAULT_API_KEY = "ganti-dengan-kunci-rahasia"

# Kelas placeholder; ganti lewat variabel CLASSES di .env setelah tim memilih lima kelas final.
PLACEHOLDER_CLASSES = ["car_horn", "engine_idling", "drilling", "jackhammer", "siren"]


def api_key() -> str:
    return os.getenv("API_KEY", "")


def max_upload_bytes() -> int:
    return int(float(os.getenv("MAX_UPLOAD_MB", "10")) * 1024 * 1024)


def allowed_extensions() -> set:
    raw = os.getenv("ALLOWED_EXTENSIONS", "wav,mp3,flac")
    return {e.strip().lower().lstrip(".") for e in raw.split(",") if e.strip()}


def model_path() -> str:
    return os.getenv("MODEL_PATH", "models/best_model.joblib")


def classes() -> list:
    raw = os.getenv("CLASSES", "")
    parsed = [c.strip() for c in raw.split(",") if c.strip()]
    return parsed or PLACEHOLDER_CLASSES
