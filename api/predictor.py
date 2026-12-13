"""Pemuat model dan prediksi.

Jika file model (MODEL_PATH) belum ada, dipakai StubPredictor yang menghasilkan
prediksi PALSU tetapi konsisten (berdasarkan hash isi file). Tujuannya hanya agar
API dan antarmuka bisa dikembangkan sebelum model asli jadi. Hasil dengan
model_name "stub" tidak boleh dipakai sebagai hasil penelitian.

Model asli: file .joblib berisi estimator scikit-learn (atau Pipeline) yang punya
`predict_proba` dan `classes_`. Model CNN (Keras/PyTorch) perlu pemuat lain.
Peringatan keamanan: joblib memuat pickle, yang dapat menjalankan kode. Muat hanya
file model buatan tim sendiri.
"""
import hashlib
import logging
import os
import random
from functools import lru_cache

from api import config
from api.features import extract_features

log = logging.getLogger("api.predictor")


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


class SklearnPredictor:
    def __init__(self, model, name: str = "random_forest", version: str = "v1"):
        self.model = model
        self.name = name
        self.version = version
        self.classes = [str(c) for c in model.classes_]

    def predict(self, y, sr, raw: bytes) -> dict:
        features = extract_features(y, sr).reshape(1, -1)
        scores = self.model.predict_proba(features)[0]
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
        return SklearnPredictor(joblib.load(path))
    log.warning("Model %s tidak ditemukan. Memakai StubPredictor (prediksi PALSU).", path)
    return StubPredictor(config.classes())
