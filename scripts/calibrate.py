"""Hitung CALIBRATION_OFFSET_DB dari satu rekaman referensi.

Cara: rekam suara stabil (mis. musik/derau tetap) dengan ponsel yang sama sambil membaca
sound level meter (alat atau aplikasi yang sudah terkalibrasi) dalam dB(A). Lalu jalankan:

    python -m scripts.calibrate rekaman_referensi.wav 68.5

Salin nilai yang dicetak ke .env sebagai CALIBRATION_OFFSET_DB. Gunakan beberapa rekaman
referensi pada tingkat berbeda dan ambil rata-ratanya; selisih antarrekaman menunjukkan
seberapa andal pendekatan ini untuk perangkatmu.
"""
import sys

from api.features import estimate_dbfs_a, load_audio


def main(path: str, reference_db: float) -> None:
    with open(path, "rb") as f:
        y, sr, _ = load_audio(f.read())
    dbfs_level = estimate_dbfs_a(y, sr)  # level mentah, tanpa offset dan tanpa pemotongan
    print(f"Level rekaman tanpa offset : {dbfs_level:.1f} dBFS(A)")
    print(f"Pembacaan alat referensi   : {reference_db:.1f} dB(A)")
    print(f"CALIBRATION_OFFSET_DB      = {reference_db - dbfs_level:.1f}")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("Pemakaian: python -m scripts.calibrate <file_audio> <dB_alat_referensi>")
    main(sys.argv[1], float(sys.argv[2]))
