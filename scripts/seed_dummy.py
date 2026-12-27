"""Isi data contoh untuk pengembangan: python -m scripts.seed_dummy [--n 200] [--reset] [--force]

Data berlokasi, berjam, dan berlevel dB agar dashboard per lokasi bisa dicoba.
Kelima kelas di bawah hanyalah PLACEHOLDER; samakan dengan kelas final tim.
Semua data diberi source "dummy" sehingga mudah dibedakan dan dihapus (--reset).
"""
import argparse
import random
from datetime import datetime, timedelta, timezone

from api import config
from api.database import get_db, init_db

PLACEHOLDER_CLASSES = config.PLACEHOLDER_CLASSES
MODELS = ["random_forest", "svm", "cnn"]
LOCAL_UTC_OFFSET_H = 8  # WITA, hanya untuk membuat data contoh

# lokasi: (tingkat dasar dB, jam ramai, bobot kelas)
LOCATIONS = {
    "Pasar Badung": (70, range(6, 11), {"street_music": 4, "car_horn": 3, "engine_idling": 2, "siren": 1, "jackhammer": 1}),
    "Terminal Ubung": (74, range(15, 19), {"engine_idling": 5, "car_horn": 4, "siren": 1, "street_music": 1, "jackhammer": 1}),
    "Pantai Kuta": (64, range(10, 14), {"street_music": 4, "car_horn": 2, "siren": 2, "engine_idling": 1, "jackhammer": 1}),
}
CLASS_BOOST_DB = {"jackhammer": 7, "car_horn": 4, "siren": 4, "engine_idling": 2, "street_music": 1}


def make_recordings(n: int, classes=PLACEHOLDER_CLASSES, seed: int = 42) -> list:
    rng = random.Random(seed)
    now = datetime.now(timezone.utc)
    limit = config.noise_limit_db()
    docs = []
    for i in range(n):
        loc_name = rng.choice(list(LOCATIONS))
        base, peak_hours, class_weights = LOCATIONS[loc_name]
        weights = [class_weights.get(c, 1) for c in classes]
        true_label = rng.choices(classes, weights)[0]
        predicted = true_label if rng.random() < 0.8 else rng.choice(classes)

        # Jam lokal: jam ramai 4x lebih sering
        hours = list(range(24))
        local_hour = rng.choices(hours, [4 if h in peak_hours else 1 for h in hours])[0]
        day = now - timedelta(days=rng.randint(0, 29))
        local_dt = day.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(
            hours=local_hour, minutes=rng.randint(0, 59), seconds=rng.randint(0, 59)
        )
        recorded_at = local_dt - timedelta(hours=LOCAL_UTC_OFFSET_H)
        if recorded_at > now:
            recorded_at -= timedelta(days=1)

        level = base + (6 if local_hour in peak_hours else 0) + CLASS_BOOST_DB.get(true_label, 0) - 4 + rng.gauss(0, 3)
        level = round(min(max(level, 35), 110), 1)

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
                "level_db": level,
                "noise_limit_db": float(limit),
                "status": "bising" if level >= limit else "normal",
                "location": {"name": loc_name, "key": loc_name.casefold()},
                "recorded_at": recorded_at,
                "created_at": recorded_at + timedelta(minutes=rng.randint(1, 30)),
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
    parser.add_argument("--reset", action="store_true", help='hapus dulu data contoh lama (hanya yang source "dummy")')
    parser.add_argument("--force", action="store_true", help="tetap isi walau database tidak kosong")
    args = parser.parse_args()

    db = init_db(get_db())
    if args.reset:
        removed = db.recordings.delete_many({"source": "dummy"}).deleted_count
        print(f"Dihapus: {removed} rekaman contoh lama.")
    if db.recordings.estimated_document_count() > 0 and not (args.force or args.reset):
        raise SystemExit("Koleksi recordings sudah berisi data. Gunakan --reset (hapus data contoh lama) atau --force.")

    db.recordings.insert_many(make_recordings(args.n))
    for m in make_models():
        db.models.update_one({"name": m["name"], "version": m["version"]}, {"$setOnInsert": m}, upsert=True)
    print(f"Selesai: {args.n} rekaman contoh dan {len(MODELS)} model contoh dimasukkan ke '{db.name}'.")
