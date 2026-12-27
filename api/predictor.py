"""Pemuat model dan prediksi.

Jika file model (MODEL_PATH) belum ada, dipakai StubPredictor yang menghasilkan
prediksi PALSU tetapi konsisten (berdasarkan hash isi file). Tujuannya hanya agar
API dan antarmuka bisa dikembangkan sebelum model asli jadi. Hasil dengan
model_name "stub" tidak boleh dipakai sebagai hasil penelitian.

Model asli: file .joblib berisi estimator scikit-learn (atau Pipeline) yang punya
`predict_proba` dan `classes_`, dilatih dengan fitur dari api/features.py. Jika model dilatih dengan
label angka (LabelEncoder), nama kelas dibaca dari label_encoder.joblib di folder yang sama.
Model CNN (Keras/PyTorch) perlu pemuat lain; saat ini yang dipakai model scikit-learn.
Peringatan keamanan: joblib memuat pickle, yang dapat menjalankan kode. Muat hanya
file model buatan tim sendiri, dan pakai versi scikit-learn yang sama dengan saat melatih.
"""
import hashlib
import logging
import os
import random
from functools import lru_cache

from api import config
from api.features import window_features

log = logging.getLogger("api.predictor")


class ModelNotReadyError(RuntimeError):
    """File model ada tetapi tidak dapat dipakai (mis. label encoder hilang atau versi tidak cocok)."""


class StubPredictor:
    name = "stub"
    version = "v0"

    def __init__(self, classes):
        self.classes = list(classes)

    def predict(self, y, sr, raw: bytes) -> dict:
        rng = random.Random(hashlib.sha256(raw).hexdigest())
        weights = [rng.random() ** 3 + 0.01 for _ in self.classes]
        total = sum(weights)
        probs = {c: w / total for c, w in zip(self.classes, weights)}
        return _result(probs)


def _class_names(model, encoder) -> list:
    """Nama kelas sesuai urutan kolom predict_proba."""
    raw = list(model.classes_)
    if all(isinstance(c, str) for c in raw):
        return [str(c) for c in raw]
    if encoder is None:
        raise ModelNotReadyError(
            "Model dilatih dengan label angka tetapi label_encoder.joblib tidak ditemukan. "
            f"Letakkan di {config.label_encoder_path()} (atau atur LABEL_ENCODER_PATH)."
        )
    return [str(encoder.classes_[int(c)]) for c in raw]


def _detect_name(model) -> str:
    inner = model.steps[-1][1] if hasattr(model, "steps") else model
    kind = type(inner).__name__
    if "RandomForest" in kind:
        return "random_forest"
    if kind in ("SVC", "LinearSVC", "NuSVC"):
        return "svm"
    return "random_forest"


class SklearnPredictor:
    def __init__(self, model, encoder=None, name: str = None, version: str = "v1"):
        self.model = model
        self.name = name or _detect_name(model)
        self.version = version
        self.classes = _class_names(model, encoder)

    def predict(self, y, sr, raw: bytes) -> dict:
        # Satu prediksi per jendela 4 detik, lalu probabilitasnya dirata-ratakan.
        scores = self.model.predict_proba(window_features(y, sr)).mean(axis=0)
        return _result({c: float(p) for c, p in zip(self.classes, scores)})


def _result(probs: dict) -> dict:
    best = max(probs, key=probs.get)
    return {
        "predicted_class": best,
        "confidence": min(1.0, max(0.0, float(probs[best]))),
        "probabilities": {c: round(float(p), 6) for c, p in probs.items()},
    }


@lru_cache(maxsize=1)
def get_predictor():
    path = config.model_path()
    if os.path.exists(path):
        import joblib

        log.info("Memuat model dari %s", path)
        try:
            model = joblib.load(path)
            encoder_path = config.label_encoder_path()
            encoder = joblib.load(encoder_path) if os.path.exists(encoder_path) else None
            return SklearnPredictor(model, encoder, version=config.model_version())
        except ModelNotReadyError:
            raise
        except Exception as exc:  # noqa: BLE001 - pickle gagal, versi scikit-learn beda, dll.
            raise ModelNotReadyError(
                f"Model tidak dapat dimuat ({type(exc).__name__}: {exc}). "
                "Pastikan versi scikit-learn sama dengan saat melatih."
            ) from exc
    log.warning("Model %s tidak ditemukan. Memakai StubPredictor (prediksi PALSU).", path)
    return StubPredictor(config.classes())
