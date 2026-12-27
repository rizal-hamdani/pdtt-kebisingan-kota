"""Konfigurasi API dari variabel lingkungan (.env)."""
import os

from dotenv import load_dotenv

load_dotenv()

DEFAULT_API_KEY = "ganti-dengan-kunci-rahasia"

# Kelas placeholder; ganti lewat variabel CLASSES di .env setelah tim memilih lima kelas final.
PLACEHOLDER_CLASSES = ["car_horn", "engine_idling", "jackhammer", "siren", "street_music"]


def api_key() -> str:
    return os.getenv("API_KEY", "")


def max_upload_bytes() -> int:
    return int(float(os.getenv("MAX_UPLOAD_MB", "10")) * 1024 * 1024)


def allowed_extensions() -> set:
    raw = os.getenv("ALLOWED_EXTENSIONS", "wav,mp3,flac")
    return {e.strip().lower().lstrip(".") for e in raw.split(",") if e.strip()}


def model_path() -> str:
    return os.getenv("MODEL_PATH", "models/best_model.joblib")


def label_encoder_path() -> str:
    """LabelEncoder dari pelatihan (nama kelas). Bawaan: label_encoder.joblib di folder yang sama dengan model."""
    default = os.path.join(os.path.dirname(model_path()), "label_encoder.joblib")
    return os.getenv("LABEL_ENCODER_PATH", default)


def model_version() -> str:
    return os.getenv("MODEL_VERSION", "v1")


def classes() -> list:
    raw = os.getenv("CLASSES", "")
    parsed = [c.strip() for c in raw.split(",") if c.strip()]
    return parsed or PLACEHOLDER_CLASSES


def noise_limit_db() -> float:
    """Ambang status "bising" dalam dB(A). Bawaan 70 (baku mutu Kepmen LH 48/1996 untuk perdagangan dan jasa)."""
    return float(os.getenv("NOISE_LIMIT_DB", "70"))


def calibration_offset_db() -> float:
    """Pengali kalibrasi: level dB = dBFS rekaman + offset. Tentukan dengan membandingkan dengan sound level meter."""
    return float(os.getenv("CALIBRATION_OFFSET_DB", "90"))


def timezone_name() -> str:
    return os.getenv("APP_TIMEZONE", "Asia/Makassar")
