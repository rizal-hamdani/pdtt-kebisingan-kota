"""Isi data contoh untuk pengembangan: python -m scripts.seed_dummy [--n 200] [--force]

Kelima kelas di bawah hanyalah PLACEHOLDER. Ganti dengan lima kelas final
yang dipilih tim (lihat README, bagian "Kelas yang Digunakan").
"""
import argparse
import random
from datetime import datetime, timedelta, timezone

from api.database import get_db, init_db

PLACEHOLDER_CLASSES = ["car_horn", "engine_idling", "drilling", "jackhammer", "siren"]
MODELS = ["random_forest", "svm", "cnn"]


def make_recordings(n: int, classes=PLACEHOLDER_CLASSES, seed: int = 42) -> list:
    rng = random.Random(seed)
    now = datetime.now(timezone.utc)
    docs = []
    for i in range(n):
        true_label = rng.choice(classes)
        # 80% benar, sisanya salah, supaya matriks konfusi ada isinya
        predicted = true_label if rng.random() < 0.8 else rng.choice(classes)
        confidence = round(rng.uniform(0.6, 0.99) if predicted == true_label else rng.uniform(0.4, 0.8), 4)
        rest = [c for c in classes if c != predicted]
        left = round(1 - confidence, 4)
        probs = {predicted: confidence}
        for c in rest[:-1]:
            share = round(left * rng.random() * 0.5, 4)
            probs[c] = share
            left = round(left - share, 4)
        probs[rest[-1]] = round(max(left, 0), 4)
        docs.append(
            {
                "filename": f"dummy_{i:04d}.wav",
                "source": "dummy",
                "duration_s": 5.0,
                "sample_rate": 22050,
                "true_label": true_label,
                "predicted_class": predicted,
                "confidence": confidence,
                "probabilities": probs,
                "model_name": rng.choice(MODELS),
                "model_version": "v1",
                "processing_time_ms": round(rng.uniform(80, 600), 2),
                "created_at": now - timedelta(days=rng.randint(0, 29), minutes=rng.randint(0, 1439)),
            }
        )
    return docs


def make_models(classes=PLACEHOLDER_CLASSES) -> list:
    now = datetime.now(timezone.utc)
    return [
        {
            "name": name,
            "version": "v1",
            "classes": list(classes),
            "metrics": {"accuracy": acc, "precision": acc, "recall": acc, "f1": acc},
            "is_active": name == "cnn",
            "created_at": now,
        }
        for name, acc in [("random_forest", 0.78), ("svm", 0.81), ("cnn", 0.88)]
    ]


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--n", type=int, default=200)
    parser.add_argument("--force", action="store_true", help="tetap isi walau database tidak kosong")
    args = parser.parse_args()

    db = init_db(get_db())
    if db.recordings.estimated_document_count() > 0 and not args.force:
        raise SystemExit("Koleksi recordings sudah berisi data. Gunakan --force bila memang yakin.")

    db.recordings.insert_many(make_recordings(args.n))
    for m in make_models():
        db.models.update_one({"name": m["name"], "version": m["version"]}, {"$setOnInsert": m}, upsert=True)
    print(f"Selesai: {args.n} rekaman contoh dan {len(MODELS)} model contoh dimasukkan ke '{db.name}'.")
