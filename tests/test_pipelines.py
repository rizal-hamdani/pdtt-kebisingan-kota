from datetime import datetime, timezone

import mongomock
import pytest

from api import pipelines
from scripts.seed_dummy import make_models, make_recordings


@pytest.fixture
def db():
    d = mongomock.MongoClient()["test"]
    d.recordings.insert_many(make_recordings(100))
    return d


def test_overview_total(db):
    o = pipelines.overview(db)
    assert o["total"] == 100
    assert 0 < o["avg_confidence"] < 1


def test_overview_kosong():
    d = mongomock.MongoClient()["kosong"]
    assert pipelines.overview(d)["total"] == 0


def test_per_class_menjumlah_ke_total(db):
    rows = pipelines.per_class(db)
    assert sum(r["count"] for r in rows) == 100
    counts = [r["count"] for r in rows]
    assert counts == sorted(counts, reverse=True)


def test_per_day(db):
    rows = pipelines.per_day(db, days=60)
    assert sum(r["count"] for r in rows) == 100
    dates = [r["date"] for r in rows]
    assert dates == sorted(dates)


def test_per_model(db):
    rows = pipelines.per_model(db)
    assert sum(r["count"] for r in rows) == 100
    assert {r["model"] for r in rows} <= {"random_forest", "svm", "cnn"}


def test_confusion_pairs_hanya_data_berlabel(db):
    db.recordings.insert_one(
        {
            "filename": "tanpa_label.wav", "source": "upload", "duration_s": 5.0,
            "true_label": None, "predicted_class": "siren", "confidence": 0.9,
            "model_name": "cnn", "created_at": datetime.now(timezone.utc),
        }
    )
    rows = pipelines.confusion_pairs(db)
    assert sum(r["count"] for r in rows) == 100


def test_data_seed_sesuai_skema():
    for r in make_recordings(50):
        assert 0 <= r["confidence"] <= 1
        assert abs(sum(r["probabilities"].values()) - 1) < 0.01
    assert sum(m["is_active"] for m in make_models()) == 1
