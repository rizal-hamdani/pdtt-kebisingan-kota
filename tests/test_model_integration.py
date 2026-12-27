"""Pastikan API memproses audio persis seperti notebook Indira dan memuat model berlabel angka."""
import joblib
import librosa
import numpy as np
import pytest
from fastapi.testclient import TestClient
from sklearn.ensemble import RandomForestClassifier
from sklearn.preprocessing import LabelEncoder

from api import predictor
from api.features import AudioDecodeError, load_audio, window_features
from api.main import create_app
from tests.test_api import KEY, db, env, post_audio, wav_bytes  # noqa: F401  (fixture bersama)

SR = 22050


def referensi_notebook(y):
    """Salinan logika predict_kebisingan.py milik Indira (sumber kebenaran)."""
    panjang = SR * 4
    rows = []
    for mulai in range(0, len(y), panjang):
        seg = y[mulai:mulai + panjang]
        if mulai > 0 and len(seg) < SR:
            break
        if len(seg) < panjang:
            seg = np.pad(seg, (0, panjang - len(seg)))
        m = librosa.feature.mfcc(y=seg, sr=SR, n_mfcc=40)
        rows.append(np.concatenate([m.mean(axis=1), m.std(axis=1)]))
    return np.array(rows)


@pytest.mark.parametrize("detik", [1.0, 4.0, 4.5, 5.0, 9.3])
def test_window_features_sama_dengan_notebook(detik):
    rng = np.random.default_rng(0)
    y = (0.1 * rng.standard_normal(int(SR * detik))).astype(np.float32)
    got, want = window_features(y, SR), referensi_notebook(y)
    assert got.shape == want.shape and got.shape[1] == 80
    np.testing.assert_allclose(got, want, rtol=1e-6)


def test_sisa_kurang_dari_1_detik_dibuang():
    y = np.zeros(int(SR * 4.8), dtype=np.float32)
    assert len(window_features(y, SR)) == 1
    y = np.zeros(int(SR * 5.2), dtype=np.float32)
    assert len(window_features(y, SR)) == 2


def test_audio_terlalu_pendek_ditolak():
    with pytest.raises(AudioDecodeError, match="terlalu pendek"):
        load_audio(wav_bytes(seconds=0.3))


def _simpan_model(tmp_path, dengan_encoder=True):
    names = ["car_horn", "engine_idling", "jackhammer", "siren", "street_music"]
    le = LabelEncoder().fit(names)
    X, y = [], []
    for idx, freq in zip(range(5), [300, 600, 1200, 2400, 4800]):
        for k in range(6):
            sig, sr, _ = load_audio(wav_bytes(freq=freq + 7 * k, seconds=2))
            X.append(window_features(sig, sr).mean(axis=0))
            y.append(idx)
    joblib.dump(RandomForestClassifier(n_estimators=20, random_state=0).fit(X, y), tmp_path / "best_model.joblib")
    if dengan_encoder:
        joblib.dump(le, tmp_path / "label_encoder.joblib")
    return names


def test_model_label_angka_dengan_encoder(monkeypatch, tmp_path, db):
    names = _simpan_model(tmp_path)
    monkeypatch.setenv("MODEL_PATH", str(tmp_path / "best_model.joblib"))
    predictor.get_predictor.cache_clear()
    client = TestClient(create_app(db))

    assert client.get("/health").json()["classes"] == names
    r = post_audio(client, wav_bytes(freq=2405, seconds=6)).json()
    assert r["predicted_class"] == "siren" and r["model_name"] == "random_forest"
    assert set(r["probabilities"]) == set(names)


def test_label_angka_tanpa_encoder_memberi_503(monkeypatch, tmp_path, db):
    _simpan_model(tmp_path, dengan_encoder=False)
    monkeypatch.setenv("MODEL_PATH", str(tmp_path / "best_model.joblib"))
    predictor.get_predictor.cache_clear()
    client = TestClient(create_app(db))
    r = post_audio(client, wav_bytes())
    assert r.status_code == 503 and "label_encoder" in r.json()["detail"]
