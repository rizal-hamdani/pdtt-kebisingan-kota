"""Pemuatan audio dan ekstraksi fitur MFCC.

PENTING: fungsi `extract_features` harus IDENTIK dengan yang dipakai saat melatih
model (Gek Indah/Indira). Jika berbeda (jumlah MFCC, sample rate, statistik yang
dihitung), prediksi akan salah tanpa pesan galat. Sepakati bersama lalu sesuaikan
konstanta di bawah.
"""
import io

import numpy as np

SAMPLE_RATE = 22050
N_MFCC = 40
MAX_SECONDS = 30  # batasi durasi yang diproses agar server tidak kewalahan


class AudioDecodeError(ValueError):
    """File tidak dapat dibaca sebagai audio."""


def load_audio(data: bytes):
    """Kembalikan (sinyal mono, sample rate, durasi detik)."""
    import librosa  # impor di sini agar API tetap bisa start walau librosa lambat dimuat

    try:
        y, sr = librosa.load(io.BytesIO(data), sr=SAMPLE_RATE, mono=True, duration=MAX_SECONDS)
    except Exception as exc:  # noqa: BLE001 - beragam jenis galat dari decoder
        raise AudioDecodeError("File tidak dapat dibaca sebagai audio") from exc
    if y.size == 0:
        raise AudioDecodeError("Audio kosong")
    return y, int(sr), float(len(y) / sr)


def extract_features(y: np.ndarray, sr: int) -> np.ndarray:
    """Rata-rata dan simpangan baku tiap koefisien MFCC -> vektor 2 * N_MFCC."""
    import librosa

    mfcc = librosa.feature.mfcc(y=y, sr=sr, n_mfcc=N_MFCC)
    return np.concatenate([mfcc.mean(axis=1), mfcc.std(axis=1)])
