"""Tes level dB, waktu rekam, lokasi, pipeline per lokasi, dan rekomendasi."""
from datetime import datetime, timedelta, timezone

import mongomock
import numpy as np
import pytest
from fastapi import HTTPException

from api import pipelines, predictor
from api.features import estimate_level_db, noise_status
from api.main import create_app
from api.recommendations import MIN_SAMPLES, recommend
from api.timeutil import parse_recorded_at

from fastapi.testclient import TestClient
from tests.test_api import KEY, post_audio, wav_bytes


def sine(freq, amp=0.3, sr=22050, seconds=1.0):
    t = np.linspace(0, seconds, int(sr * seconds), endpoint=False)
    return amp * np.sin(2 * np.pi * freq * t), sr


# --- level dB(A) ------------------------------------------------------------

def test_level_sinus_1khz_sesuai_hitungan_manual():
    # 1 kHz: bobot A ~ 0 dB. RMS = 0.3/sqrt(2) -> -13.47 dBFS; + offset 90 = 76.5
    y, sr = sine(1000)
    assert estimate_level_db(y, sr, offset_db=90) == pytest.approx(76.5, abs=0.2)


def test_level_turun_6db_saat_amplitudo_separuh():
    a = estimate_level_db(*sine(1000, 0.4), offset_db=90)
    b = estimate_level_db(*sine(1000, 0.2), offset_db=90)
    assert a - b == pytest.approx(6.02, abs=0.05)


def test_bobot_a_meredam_frekuensi_rendah():
    # 100 Hz diredam sekitar 19 dB dibanding 1 kHz pada amplitudo sama
    low, high = estimate_level_db(*sine(100), offset_db=90), estimate_level_db(*sine(1000), offset_db=90)
    assert high - low == pytest.approx(19.1, abs=0.5)


def test_level_hening_dibatasi_nol_dan_offset_berlaku():
    assert estimate_level_db(np.zeros(22050), 22050, offset_db=90) == 0.0
    y, sr = sine(1000)
    assert estimate_level_db(y, sr, offset_db=100) - estimate_level_db(y, sr, offset_db=90) == pytest.approx(10, abs=1e-6)


def test_level_panjang_ganjil_dan_genap_konsisten():
    y, sr = sine(1000, seconds=1.0)
    assert estimate_level_db(y[:-1], sr, offset_db=90) == pytest.approx(estimate_level_db(y, sr, offset_db=90), abs=0.1)


def test_status_batas():
    assert noise_status(69.9, 70) == "normal"
    assert noise_status(70.0, 70) == "bising"


# --- waktu rekam ------------------------------------------------------------

def test_waktu_tanpa_zona_dianggap_wita():
    assert parse_recorded_at("2026-12-14T10:30") == datetime(2026, 12, 14, 2, 30, tzinfo=timezone.utc)


def test_waktu_dengan_zona_dihormati():
    assert parse_recorded_at("2026-12-14T10:30:00Z") == datetime(2026, 12, 14, 10, 30, tzinfo=timezone.utc)
    assert parse_recorded_at("2026-12-14T10:30+07:00") == datetime(2026, 12, 14, 3, 30, tzinfo=timezone.utc)


def test_waktu_kosong_atau_salah_atau_masa_depan():
    assert parse_recorded_at(None) is None and parse_recorded_at("  ") is None
    with pytest.raises(HTTPException) as e:
        parse_recorded_at("kemarin sore")
    assert e.value.status_code == 400
    future = (datetime.now(timezone.utc) + timedelta(days=2)).strftime("%Y-%m-%dT%H:%M:%SZ")
    with pytest.raises(HTTPException) as e:
        parse_recorded_at(future)
    assert e.value.status_code == 400


# --- /predict: dB, status, waktu, lokasi -------------------------------------

@pytest.fixture
def client_db(monkeypatch, tmp_path):
    monkeypatch.setenv("API_KEY", "kunci-tes")
    monkeypatch.setenv("MODEL_PATH", str(tmp_path / "tidak_ada.joblib"))
    predictor.get_predictor.cache_clear()
    db = mongomock.MongoClient()["t"]
    yield TestClient(create_app(db)), db
    predictor.get_predictor.cache_clear()


def test_predict_menyertakan_level_dan_status(client_db, monkeypatch):
    client, db = client_db
    monkeypatch.setenv("NOISE_LIMIT_DB", "10")
    body = post_audio(client, wav_bytes()).json()
    assert body["status"] == "bising" and body["noise_limit_db"] == 10.0 and body["level_db"] > 10
    monkeypatch.setenv("NOISE_LIMIT_DB", "200")
    assert post_audio(client, wav_bytes()).json()["status"] == "normal"
    doc = db.recordings.find_one()
    assert isinstance(doc["level_db"], float) and doc["status"] in ("normal", "bising")


def test_predict_waktu_rekam_disimpan_utc(client_db):
    client, db = client_db
    r = post_audio(client, wav_bytes(), recorded_at="2026-12-14T10:30", location_name="Pasar Badung")
    assert r.status_code == 200
    assert db.recordings.find_one()["recorded_at"].replace(tzinfo=timezone.utc) == datetime(2026, 12, 14, 2, 30, tzinfo=timezone.utc)
    assert r.json()["location_name"] == "Pasar Badung"


def test_predict_waktu_rekam_salah_ditolak(client_db):
    client, db = client_db
    assert post_audio(client, wav_bytes(), recorded_at="bukan-waktu").status_code == 400
    assert db.recordings.count_documents({}) == 0


def test_lokasi_dengan_penulisan_beda_disatukan(client_db):
    client, db = client_db
    post_audio(client, wav_bytes(freq=300), location_name="Pasar Badung")
    post_audio(client, wav_bytes(freq=500), location_name="  pasar   BADUNG ")
    assert {d["location"]["name"] for d in db.recordings.find()} == {"Pasar Badung"}
    assert client.get("/recordings?location=pasar badung", headers=KEY).json()["total"] == 2


def test_recordings_filter_status_dan_lokasi(client_db, monkeypatch):
    client, db = client_db
    monkeypatch.setenv("NOISE_LIMIT_DB", "10")
    post_audio(client, wav_bytes(), location_name="A")
    monkeypatch.setenv("NOISE_LIMIT_DB", "200")
    post_audio(client, wav_bytes(freq=700), location_name="B")
    assert client.get("/recordings?status=bising", headers=KEY).json()["total"] == 1
    assert client.get("/recordings?status=normal&location=B", headers=KEY).json()["total"] == 1
    assert client.get("/recordings?status=ngawur", headers=KEY).status_code == 422
    item = client.get("/recordings?location=A", headers=KEY).json()["items"][0]
    assert item["location_name"] == "A" and item["status"] == "bising" and item["level_db"] > 0


def test_stats_memuat_per_lokasi_dan_rekomendasi(client_db):
    client, _ = client_db
    for i in range(3):
        post_audio(client, wav_bytes(freq=300 + 100 * i), location_name="Terminal", recorded_at="2026-12-10T08:00")
    s = client.get("/stats", headers=KEY).json()
    assert s["noise_limit_db"] == 70.0 and s["timezone"] == "Asia/Makassar" and s["avg_level_db"] > 0
    loc = s["per_location"][0]
    assert loc["location"] == "Terminal" and loc["count"] == 3 and loc["noisiest_hour"] == 8
    assert loc["recommendation"]["priority"] == "data_kurang"  # baru 3 rekaman


# --- pipeline per lokasi -----------------------------------------------------

def rec(loc, level, cls, utc_dt, limit=70):
    return {
        "filename": "x.wav", "source": "dummy", "duration_s": 5.0, "predicted_class": cls, "confidence": 0.9,
        "model_name": "cnn", "level_db": float(level), "status": "bising" if level >= limit else "normal",
        "created_at": utc_dt, "recorded_at": utc_dt, **({"location": {"name": loc, "key": loc.casefold()}} if loc else {}),
    }


def utc(h, m=0, day=10):
    return datetime(2026, 12, day, h, m, tzinfo=timezone.utc)


def test_per_lokasi_jam_wita_dominan_dan_min_sampel():
    db = mongomock.MongoClient()["t"]
    db.recordings.insert_many([
        rec("Pasar", 80, "car_horn", utc(2, 10)), rec("Pasar", 82, "car_horn", utc(2, 20)), rec("Pasar", 84, "car_horn", utc(2, 30)),  # 10 WITA
        rec("Pasar", 95, "siren", utc(20)),  # 04 WITA, hanya 1 rekaman: tidak boleh jadi "jam paling bising"
        rec("Pasar", 60, "car_horn", utc(7)), rec("Pasar", 60, "car_horn", utc(7, 30)),  # 15 WITA
        rec(None, 99, "siren", utc(2)),  # tanpa lokasi: diabaikan
    ])
    (loc,) = pipelines.per_location(db, "Asia/Makassar")
    assert loc["count"] == 6 and loc["avg_level_db"] == 76.8 and loc["max_level_db"] == 95.0
    assert loc["pct_bising"] == 66.7
    assert loc["dominant_class"] == "car_horn" and loc["class_counts"] == {"car_horn": 5, "siren": 1}
    assert loc["noisiest_hour"] == 10 and loc["noisiest_hour_count"] == 3
    assert [h["hour"] for h in loc["hourly"]] == [4, 10, 15]


def test_per_lokasi_cadangan_bila_semua_jam_sedikit():
    db = mongomock.MongoClient()["t"]
    db.recordings.insert_many([rec("Kecil", 60, "siren", utc(1)), rec("Kecil", 75, "siren", utc(5))])
    (loc,) = pipelines.per_location(db)
    assert loc["noisiest_hour"] == 13 and loc["noisiest_hour_count"] == 1  # 05 UTC = 13 WITA


def test_per_lokasi_urut_rata_rata_tertinggi():
    db = mongomock.MongoClient()["t"]
    db.recordings.insert_many([rec("Tenang", 50, "siren", utc(1)), rec("Ribut", 90, "siren", utc(1))])
    assert [l["location"] for l in pipelines.per_location(db)] == ["Ribut", "Tenang"]


def test_per_lokasi_kosong_dan_overview_baru():
    db = mongomock.MongoClient()["t"]
    assert pipelines.per_location(db) == []
    assert pipelines.overview(db)["bising_count"] == 0
    db.recordings.insert_many([rec("A", 80, "siren", utc(1)), rec("A", 50, "siren", utc(1))])
    o = pipelines.overview(db)
    assert o["avg_level_db"] == 65.0 and o["bising_count"] == 1


# --- rekomendasi ------------------------------------------------------------

def loc_stub(**kw):
    base = {"location": "Pasar", "count": 20, "avg_level_db": 75.0, "pct_bising": 70.0,
            "dominant_class": "car_horn", "noisiest_hour": 9, "noisiest_hour_count": 6}
    return {**base, **kw}


def test_rekomendasi_tingkat_prioritas():
    assert recommend(loc_stub(count=MIN_SAMPLES - 1), 70)["priority"] == "data_kurang"
    high = recommend(loc_stub(), 70)
    assert high["priority"] == "tinggi" and "09.00-09.59" in high["text"] and "klakson" in high["text"]
    assert recommend(loc_stub(pct_bising=30, avg_level_db=66), 70)["priority"] == "sedang"
    assert recommend(loc_stub(pct_bising=5, avg_level_db=55), 70)["priority"] == "rendah"
    assert recommend(loc_stub(pct_bising=10, avg_level_db=72), 70)["priority"] == "tinggi"  # rata-rata di atas ambang


def test_rekomendasi_kelas_tak_dikenal_tetap_berisi_saran():
    r = recommend(loc_stub(dominant_class="kelas_baru"), 70)
    assert "kelas_baru" in r["text"] and len(r["text"]) > 40


def test_waktu_di_daftar_rekaman_selalu_bertanda_utc(client_db):
    client, db = client_db
    post_audio(client, wav_bytes(), location_name="Uji", recorded_at="2026-12-13T09:15")
    item = client.get("/recordings", headers=KEY).json()["items"][0]
    assert item["recorded_at"] == "2026-12-13T01:15:00Z" and item["created_at"].endswith("Z")


def test_kalibrasi_mereproduksi_nilai_referensi(tmp_path):
    import subprocess, sys, soundfile as sf

    y, sr = sine(1000, amp=0.1, seconds=2.0)  # ~ -23 dBFS: negatif, harus tidak terpotong
    path = tmp_path / "ref.wav"
    sf.write(str(path), y, sr)
    out = subprocess.run([sys.executable, "-m", "scripts.calibrate", str(path), "65"], capture_output=True, text=True)
    offset = float(out.stdout.strip().splitlines()[-1].split("=")[1])
    assert estimate_level_db(y, sr, offset_db=offset) == pytest.approx(65.0, abs=0.1)
    assert 85 < offset < 90
