"""Pemuatan audio dan ekstraksi fitur MFCC.

PENTING: pemrosesan di sini harus IDENTIK dengan yang dipakai saat melatih model
(notebook Indira): sample rate 22050, jendela 4 detik dengan padding nol, 40 MFCC,
rata-rata dan simpangan baku. Jika berbeda, prediksi akan salah tanpa pesan galat.
tests/test_model_integration.py memeriksa kesamaan ini terhadap kode referensi dari notebook.
"""
import io

import numpy as np

SAMPLE_RATE = 22050
N_MFCC = 40
MAX_SECONDS = 30  # batasi durasi yang diproses agar server tidak kewalahan
WINDOW_SECONDS = 4  # model dilatih dengan potongan 4 detik (notebook Indira: DUR = 4)
WINDOW = SAMPLE_RATE * WINDOW_SECONDS
MIN_SECONDS = 0.5  # rekaman lebih pendek dari ini ditolak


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
    if len(y) < sr * MIN_SECONDS:
        raise AudioDecodeError(f"Rekaman terlalu pendek (minimal {MIN_SECONDS} detik)")
    return y, int(sr), float(len(y) / sr)


def extract_features(seg: np.ndarray, sr: int) -> np.ndarray:
    """Fitur satu potongan (maks. 4 detik): rata-rata dan simpangan baku 40 MFCC -> vektor 80.

    Potongan yang lebih pendek dari 4 detik dipadatkan dengan nol di akhir, persis seperti saat pelatihan.
    """
    import librosa

    if len(seg) < WINDOW:
        seg = np.pad(seg, (0, WINDOW - len(seg)))
    mfcc = librosa.feature.mfcc(y=seg, sr=sr, n_mfcc=N_MFCC)
    return np.concatenate([mfcc.mean(axis=1), mfcc.std(axis=1)])


def window_features(y: np.ndarray, sr: int) -> np.ndarray:
    """Bagi rekaman menjadi jendela 4 detik (maks. 30 detik) dan hitung fitur tiap jendela.

    Aturan sama dengan predict_kebisingan.py milik Indira: jendela berikutnya yang kurang dari 1 detik
    dibuang; jendela pertama selalu dipakai. Hasil: larik (jumlah_jendela, 80).
    """
    rows = []
    for start in range(0, len(y), WINDOW):
        seg = y[start:start + WINDOW]
        if start > 0 and len(seg) < sr:
            break
        rows.append(extract_features(seg, sr))
    return np.array(rows)


def estimate_dbfs_a(y: np.ndarray, sr: int) -> float:
    """Level berbobot A relatif terhadap skala penuh (dBFS(A)), tanpa offset dan tanpa pemotongan.

    Langkah: bobot A pada spektrum -> daya rata-rata (teorema Parseval) -> dBFS.
    Dipakai langsung oleh scripts/calibrate.py untuk menghitung offset kalibrasi.
    """
    import librosa

    n = len(y)
    spectrum = np.fft.rfft(y)
    freqs = np.fft.rfftfreq(n, 1.0 / sr)
    weight = 10 ** (librosa.A_weighting(freqs, min_db=-80.0) / 20)
    power = (np.abs(spectrum) * weight) ** 2
    if n % 2 == 0:  # bin terakhir adalah Nyquist (tidak digandakan)
        total = power[0] + 2 * power[1:-1].sum() + power[-1]
    else:
        total = power[0] + 2 * power[1:].sum()
    mean_square = total / (n * n)
    return float(10 * np.log10(max(float(mean_square), 1e-20)))


def estimate_level_db(y: np.ndarray, sr: int, offset_db: float = None) -> float:
    """Perkiraan level kebisingan dB(A) = dBFS(A) + offset kalibrasi, dibatasi 0 sampai 140.

    Mikrofon ponsel tidak terkalibrasi, jadi hasilnya PERKIRAAN. Nilai absolut hanya andal setelah
    offset dikalibrasi terhadap sound level meter (lihat scripts/calibrate.py); untuk perbandingan
    antarrekaman dengan perangkat yang sama, nilai relatifnya tetap bermakna.
    """
    from api import config

    offset = config.calibration_offset_db() if offset_db is None else offset_db
    return float(min(max(estimate_dbfs_a(y, sr) + offset, 0.0), 140.0))


def noise_status(level_db: float, limit_db: float) -> str:
    return "bising" if level_db >= limit_db else "normal"
