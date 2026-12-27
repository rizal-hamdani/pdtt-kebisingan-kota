import io

import mongomock
import numpy as np
import pytest
import soundfile as sf
from fastapi.testclient import TestClient

from api import predictor
from api.main import create_app

KEY = {"X-API-Key": "kunci-tes"}


def wav_bytes(freq=440.0, seconds=1.0, sr=22050) -> bytes:
    t = np.linspace(0, seconds, int(sr * seconds), endpoint=False)
    buf = io.BytesIO()
    sf.write(buf, 0.3 * np.sin(2 * np.pi * freq * t), sr, format="WAV")
    return buf.getvalue()


@pytest.fixture(autouse=True)
def env(monkeypatch, tmp_path):
    monkeypatch.setenv("API_KEY", "kunci-tes")
    monkeypatch.setenv("MAX_UPLOAD_MB", "10")
    monkeypatch.setenv("ALLOWED_EXTENSIONS", "wav,mp3,flac")
    monkeypatch.setenv("MODEL_PATH", str(tmp_path / "tidak_ada.joblib"))  # paksa StubPredictor
    predictor.get_predictor.cache_clear()
    yield
    predictor.get_predictor.cache_clear()


@pytest.fixture
def db():
    return mongomock.MongoClient()["test"]


@pytest.fixture
def client(db):
    return TestClient(create_app(db))


def post_audio(client, data, name="rekaman.wav", **form):
    return client.post("/predict", headers=KEY, files={"file": (name, data, "audio/wav")}, data=form)


# --- autentikasi -----------------------------------------------------------

def test_tanpa_api_key_ditolak(client):
    assert client.get("/stats").status_code == 401
    assert client.get("/recordings").status_code == 401
    assert client.post("/predict", files={"file": ("a.wav", wav_bytes())}).status_code == 401


def test_api_key_salah_ditolak(client):
    assert client.get("/stats", headers={"X-API-Key": "salah"}).status_code == 401


def test_jalur_publik_tanpa_key(client):
    assert client.get("/").status_code == 200
    r = client.get("/health")
    assert r.status_code == 200 and r.json()["status"] == "ok"


def test_api_key_belum_dikonfigurasi(monkeypatch, client):
    monkeypatch.setenv("API_KEY", "")
    assert client.get("/stats", headers=KEY).status_code == 500


def test_preflight_cors_tanpa_key(client):
    r = client.options(
        "/predict",
        headers={
            "Origin": "http://localhost:5500",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "x-api-key",
        },
    )
    assert r.status_code == 200
    assert r.headers["access-control-allow-origin"] == "http://localhost:5500"


# --- POST /predict ----------------------------------------------------------

def test_predict_berhasil_dan_tersimpan(client, db):
    r = post_audio(client, wav_bytes(), true_label="siren", location_name="Renon")
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["model_name"] == "stub"
    assert 0 <= body["confidence"] <= 1
    assert abs(sum(body["probabilities"].values()) - 1) < 0.01
    assert body["predicted_class"] in body["probabilities"]

    doc = db.recordings.find_one()
    assert str(doc["_id"]) == body["id"]
    assert doc["source"] == "upload"
    assert doc["true_label"] == "siren"
    assert doc["location"] == {"name": "Renon", "key": "renon"}
    assert isinstance(doc["duration_s"], float) and isinstance(doc["sample_rate"], int)
    assert isinstance(doc["confidence"], float) and isinstance(doc["processing_time_ms"], float)


def test_predict_konsisten_untuk_file_sama(client):
    data = wav_bytes(freq=880)
    a = post_audio(client, data).json()
    b = post_audio(client, data).json()
    assert a["predicted_class"] == b["predicted_class"] and a["probabilities"] == b["probabilities"]


def test_predict_ekstensi_ditolak(client):
    r = post_audio(client, b"isi", name="dokumen.txt")
    assert r.status_code == 400


def test_predict_nama_berbahaya_dibersihkan(client, db):
    r = post_audio(client, wav_bytes(), name="../../etc/rekaman.wav")
    assert r.status_code == 200
    assert db.recordings.find_one()["filename"] == "rekaman.wav"


def test_predict_file_kosong(client):
    assert post_audio(client, b"").status_code == 400


def test_predict_bukan_audio(client):
    r = post_audio(client, b"ini bukan audio sama sekali" * 20, name="palsu.wav")
    assert r.status_code == 400


def test_predict_terlalu_besar(monkeypatch, client):
    monkeypatch.setenv("MAX_UPLOAD_MB", "0.001")  # ~1 KB
    assert post_audio(client, wav_bytes(seconds=1.0)).status_code == 413


def test_predict_gagal_tidak_menyimpan(client, db):
    post_audio(client, b"bukan audio" * 50, name="palsu.wav")
    assert db.recordings.count_documents({}) == 0


# --- GET /recordings --------------------------------------------------------

def test_recordings_paginasi_dan_urutan(client):
    for i in range(5):
        post_audio(client, wav_bytes(freq=300 + 100 * i), name=f"r{i}.wav")
    r = client.get("/recordings?limit=2&page=1", headers=KEY).json()
    assert r["total"] == 5 and len(r["items"]) == 2 and r["page"] == 1
    assert r["items"][0]["filename"] == "r4.wav"  # terbaru dulu
    last = client.get("/recordings?limit=2&page=3", headers=KEY).json()
    assert len(last["items"]) == 1


def test_recordings_filter_kelas(client):
    for i in range(6):
        post_audio(client, wav_bytes(freq=200 + 150 * i), name=f"r{i}.wav")
    all_items = client.get("/recordings?limit=100", headers=KEY).json()["items"]
    target = all_items[0]["predicted_class"]
    expected = sum(1 for x in all_items if x["predicted_class"] == target)
    filtered = client.get(f"/recordings?class={target}", headers=KEY).json()
    assert filtered["total"] == expected
    assert all(x["predicted_class"] == target for x in filtered["items"])


def test_recordings_parameter_tidak_valid(client):
    assert client.get("/recordings?limit=1000", headers=KEY).status_code == 422
    assert client.get("/recordings?page=0", headers=KEY).status_code == 422
    assert client.get("/recordings?source=ngawur", headers=KEY).status_code == 422


# --- GET /stats -------------------------------------------------------------

def test_stats_kosong(client):
    r = client.get("/stats", headers=KEY).json()
    assert r["total_recordings"] == 0 and r["per_class"] == []


def test_stats_berisi(client):
    for i in range(4):
        post_audio(client, wav_bytes(freq=250 + 120 * i), name=f"r{i}.wav")
    r = client.get("/stats", headers=KEY).json()
    assert r["total_recordings"] == 4
    assert sum(x["count"] for x in r["per_class"]) == 4
    assert sum(x["count"] for x in r["per_day"]) == 4
    assert r["per_model"][0]["model"] == "stub"


# --- log permintaan ---------------------------------------------------------

def test_log_permintaan_tercatat(client, db):
    client.get("/stats")  # 401
    client.get("/stats", headers=KEY)  # 200
    logs = list(db.request_logs.find({"path": "/stats"}).sort("created_at", 1))
    assert [l["status_code"] for l in logs] == [401, 200]
    assert all(isinstance(l["duration_ms"], float) and l["method"] == "GET" for l in logs)


def test_kegagalan_log_tidak_merusak_respons(client, db, monkeypatch):
    def boom(*a, **k):
        raise RuntimeError("db mati")

    monkeypatch.setattr(db.request_logs, "insert_one", boom)
    assert client.get("/", headers=KEY).status_code == 200


# --- model asli (sklearn) ---------------------------------------------------

def test_model_sklearn_dimuat_dan_dipakai(monkeypatch, tmp_path, db):
    import joblib
    from sklearn.ensemble import RandomForestClassifier

    from api.features import extract_features, load_audio

    X, y = [], []
    for label, freq in [("rendah", 200), ("tinggi", 3000)]:
        for k in range(6):
            sig, sr, _ = load_audio(wav_bytes(freq=freq + 10 * k))
            X.append(extract_features(sig, sr))
            y.append(label)
    path = tmp_path / "model.joblib"
    joblib.dump(RandomForestClassifier(n_estimators=20, random_state=0).fit(X, y), path)

    monkeypatch.setenv("MODEL_PATH", str(path))
    predictor.get_predictor.cache_clear()
    client = TestClient(create_app(db))

    low = post_audio(client, wav_bytes(freq=205)).json()
    high = post_audio(client, wav_bytes(freq=3005)).json()
    assert low["model_name"] == "random_forest" and low["predicted_class"] == "rendah"
    assert high["predicted_class"] == "tinggi"
    assert set(low["probabilities"]) == {"rendah", "tinggi"}


def test_database_mati_menghasilkan_503(client, db, monkeypatch):
    from pymongo.errors import ServerSelectionTimeoutError

    def boom(*a, **k):
        raise ServerSelectionTimeoutError("mati")

    monkeypatch.setattr(db.recordings, "aggregate", boom)
    r = client.get("/stats", headers=KEY)
    assert r.status_code == 503 and "Database" in r.json()["detail"]


def test_docs_punya_skema_api_key(client):
    spec = client.get("/openapi.json").json()
    assert spec["components"]["securitySchemes"]["APIKeyHeader"]["name"] == "X-API-Key"
    assert "security" in spec["paths"]["/stats"]["get"]
    assert "security" not in spec["paths"]["/health"]["get"]


# --- antarmuka dan kelas ----------------------------------------------------

def test_health_memuat_daftar_kelas(client):
    classes = client.get("/health").json()["classes"]
    assert "siren" in classes and len(classes) == 5


def test_true_label_tidak_dikenal_ditolak(client, db):
    r = post_audio(client, wav_bytes(), true_label="Sirine")
    assert r.status_code == 400 and "siren" in r.json()["detail"]
    assert db.recordings.count_documents({}) == 0


def test_antarmuka_publik_tanpa_key_dan_tidak_dicatat(client, db):
    r = client.get("/app/")
    assert r.status_code == 200 and "text/html" in r.headers["content-type"]
    assert client.get("/app/js/api.js").status_code == 200
    assert client.get("/app/css/style.css").status_code == 200
    assert db.request_logs.count_documents({}) == 0


def test_data_tetap_butuh_key_walau_antarmuka_publik(client):
    client.get("/app/")
    assert client.get("/recordings").status_code == 401
