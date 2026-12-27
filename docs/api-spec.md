# Spesifikasi API

Base URL lokal: `http://localhost:8000`. Dokumentasi interaktif (Swagger) otomatis tersedia di `/docs`. Antarmuka web di `/app/`.

## Autentikasi

Semua endpoint kecuali `/`, `/health`, `/docs`, dan berkas antarmuka di `/app/` memerlukan header:

```
X-API-Key: <nilai API_KEY di .env>
```

Tanpa header atau dengan kunci salah, respons `401`.

> Antarmuka web meminta pengguna mengisi key di halaman dan menyimpannya di browser; key tidak tertanam di kode. Untuk demo lokal cukup, tetapi untuk produksi publik perlu autentikasi pengguna yang sebenarnya.

## Format galat

Semua galat berbentuk `{"detail": "pesan"}`.

| Kode | Arti |
|---|---|
| 400 | Ekstensi tidak diizinkan, file kosong atau bukan audio, `true_label` tidak dikenal, atau `recorded_at` salah format atau di masa depan |
| 401 | API key tidak ada atau salah |
| 413 | File melebihi `MAX_UPLOAD_MB` |
| 422 | Parameter query/form tidak valid (mis. `limit=1000`) |
| 500 | `API_KEY` belum dikonfigurasi di server |
| 503 | Database tidak dapat dihubungi |

## POST /predict

Unggah satu file audio beserta lokasi dan waktu rekam. API mengembalikan sumber suara, perkiraan level kebisingan (dB), dan status, lalu menyimpan hasilnya.

**Request**: `multipart/form-data`

| Field | Tipe | Wajib | Keterangan |
|---|---|---|---|
| `file` | file | ya | `.wav`, `.mp3`, atau `.flac`, maksimal `MAX_UPLOAD_MB` (bawaan 10 MB). Hanya 30 detik pertama yang diproses. |
| `location_name` | string | disarankan | Nama lokasi, mis. `Pasar Badung`. Huruf besar/kecil dan spasi berlebih disatukan. Tanpa lokasi, rekaman tidak muncul di dashboard per lokasi. |
| `recorded_at` | string | disarankan | Waktu rekam, format ISO, mis. `2026-12-14T10:30`. Tanpa zona dianggap waktu setempat (`APP_TIMEZONE`, bawaan `Asia/Makassar`). Boleh memakai zona (`...Z`, `...+07:00`). Tidak boleh di masa depan. Jika kosong, dashboard memakai waktu unggah. |
| `true_label` | string | tidak | Label asli bila diketahui. Harus salah satu kelas model (lihat `classes` di `/health`), jika tidak respons `400` |

Contoh:

```bash
curl -X POST http://localhost:8000/predict \
  -H "X-API-Key: kunci-rahasia" \
  -F "file=@rekaman_01.wav" \
  -F "location_name=Pasar Badung" \
  -F "recorded_at=2026-12-14T10:30"
```

**Response 200**

```json
{
  "id": "665f1c2e9a1b2c3d4e5f6a7b",
  "filename": "rekaman_01.wav",
  "predicted_class": "car_horn",
  "confidence": 0.91,
  "probabilities": {"car_horn": 0.91, "siren": 0.05, "engine_idling": 0.04},
  "model_name": "random_forest",
  "model_version": "v1",
  "duration_s": 5.0,
  "processing_time_ms": 214.5,
  "level_db": 74.4,
  "noise_limit_db": 70.0,
  "status": "bising",
  "location_name": "Pasar Badung",
  "recorded_at": "2026-12-14T02:30:00Z",
  "created_at": "2026-12-14T04:12:00Z"
}
```

`model_name` bernilai `"stub"` bila file model belum ada. Itu prediksi PALSU untuk pengembangan, jangan dipakai sebagai hasil.

## GET /recordings

Daftar rekaman, terbaru lebih dulu.

| Query | Tipe | Bawaan | Keterangan |
|---|---|---|---|
| `page` | int | 1 | Mulai dari 1 |
| `limit` | int | 20 | 1 sampai 100 |
| `class` | string | - | Filter kelas prediksi |
| `source` | string | - | `urbansound8k`, `field`, `upload`, atau `dummy` |
| `location` | string | - | Filter lokasi (tidak peka huruf besar/kecil) |
| `status` | string | - | `normal` atau `bising` |

**Response 200**

```json
{
  "page": 1,
  "limit": 20,
  "total": 134,
  "items": [
    {
      "id": "665f1c2e9a1b2c3d4e5f6a7b",
      "filename": "rekaman_01.wav",
      "source": "upload",
      "duration_s": 5.0,
      "true_label": null,
      "predicted_class": "car_horn",
      "confidence": 0.91,
      "model_name": "random_forest",
      "processing_time_ms": 214.5,
      "level_db": 74.4,
      "status": "bising",
      "location_name": "Pasar Badung",
      "recorded_at": "2026-12-14T02:30:00Z",
      "created_at": "2026-12-14T04:12:00Z"
    }
  ]
}
```

Semua waktu berformat UTC (berakhiran `Z`). Antarmuka menampilkannya dalam zona waktu setempat.

## GET /stats

Statistik agregat seluruh rekaman, termasuk ringkasan per lokasi dan rekomendasi.

| Query | Tipe | Bawaan | Keterangan |
|---|---|---|---|
| `days` | int | 30 | Rentang hari untuk `per_day` (1 sampai 365) |

**Response 200** (dipersingkat)

```json
{
  "total_recordings": 134,
  "avg_confidence": 0.8123,
  "avg_processing_time_ms": 231.4,
  "avg_level_db": 70.9,
  "bising_count": 69,
  "noise_limit_db": 70.0,
  "timezone": "Asia/Makassar",
  "per_class": [{"class": "siren", "count": 40, "avg_confidence": 0.88}],
  "per_day": [{"date": "2026-12-13", "count": 12}],
  "per_model": [{"model": "random_forest", "count": 134, "avg_confidence": 0.81, "avg_processing_time_ms": 231.4}],
  "per_location": [
    {
      "location": "Terminal Ubung",
      "count": 40,
      "avg_level_db": 75.0,
      "max_level_db": 88.2,
      "pct_bising": 85.0,
      "dominant_class": "engine_idling",
      "class_counts": {"engine_idling": 21, "car_horn": 12},
      "noisiest_hour": 18,
      "noisiest_hour_count": 4,
      "hourly": [{"hour": 18, "count": 4, "avg_level_db": 82.1}],
      "recommendation": {
        "priority": "tinggi",
        "text": "Terminal Ubung: 85% rekaman melampaui 70 dB(A) (rata-rata 75.0 dB). Prioritaskan pengawasan pada pukul 18.00-18.59. Sumber dominan: mesin menyala diam. Imbau pengemudi mematikan mesin saat menunggu, terutama di area parkir dan terminal."
      }
    }
  ]
}
```

- `per_day` dihitung dari waktu unggah; `per_location` memakai waktu rekam (jika kosong, waktu unggah) dalam zona waktu setempat.
- `per_location` diurutkan dari rata-rata dB tertinggi. `hourly` hanya berisi jam yang punya data.
- `noisiest_hour` dipilih dari jam dengan minimal 3 rekaman (lihat `docs/desain-database.md`). `noisiest_hour_count` menunjukkan jumlah rekaman di jam itu.
- `recommendation.priority`: `tinggi` (>= 50% bising atau rata-rata di atas ambang), `sedang` (>= 20% bising), `rendah`, atau `data_kurang` (kurang dari 5 rekaman). Teksnya saran awal berbasis aturan, bukan keputusan final.
- Saat belum ada data: `total_recordings` bernilai 0, `avg_*` bernilai `null`, dan daftar kosong.

## GET /health

Tanpa autentikasi. Untuk memeriksa apakah API, database, dan model siap.

```json
{
  "status": "ok",
  "database": "ok",
  "model": "stub",
  "model_version": "v0",
  "classes": ["car_horn", "engine_idling", "jackhammer", "siren", "street_music"]
}
```

`database` bernilai `"error"` bila MongoDB tidak terhubung. `classes` adalah daftar kelas yang dikenali model saat ini; antarmuka memakainya untuk mengisi pilihan label dan filter.

## Metode level kebisingan (dB) dan status

Level dihitung dari audio yang diunggah:

1. Spektrum sinyal diberi **bobot A** (menyerupai pendengaran manusia, sehingga dB(A)).
2. Daya rata-rata dihitung dari spektrum, lalu diubah ke dBFS (desibel terhadap skala penuh).
3. Ditambah **offset kalibrasi** (`CALIBRATION_OFFSET_DB`, bawaan 90) menjadi perkiraan dB(A), dibatasi 0 sampai 140.

Status `bising` bila level >= `NOISE_LIMIT_DB` (bawaan 70 dB(A), sama dengan baku mutu Kepmen LH 48/1996 untuk perdagangan dan jasa serta rekreasi; fasilitas umum 60). Ambang dapat diubah di `.env`.

**Keterbatasan yang harus dicantumkan di laporan:**

- Mikrofon ponsel tidak terkalibrasi, dan ponsel biasanya menerapkan pengaturan gain otomatis, sehingga nilai absolut hanyalah **perkiraan**. Nilai bawaan offset (90) hanya tebakan awal.
- Untuk mendekati nilai sebenarnya, kalibrasikan dengan satu atau beberapa rekaman referensi yang dibandingkan dengan sound level meter:
  ```bash
  python -m scripts.calibrate rekaman_referensi.wav 68.5
  ```
  Salin nilai `CALIBRATION_OFFSET_DB` yang dicetak ke `.env`, lalu restart API.
- Gunakan ponsel yang sama untuk semua rekaman lapangan agar perbandingan antarlokasi dan antarjam tetap bermakna.
- Rekaman hanya 5 detik dan hanya 30 detik pertama diproses, sehingga ini bukan pengukuran Leq standar.

## Log permintaan

Setiap permintaan ke API (termasuk yang ditolak 401, kecuali berkas antarmuka `/app/`) dicatat di koleksi `request_logs`: metode, path, kode status, durasi, IP, dan waktu. Pencatatan dilakukan setelah respons terkirim sehingga tidak memperlambat klien. Log otomatis terhapus setelah 30 hari.

## Hal yang masih perlu disepakati tim

- **Fitur MFCC** (`api/features.py`): sudah disamakan dengan notebook Indira: 22050 Hz, jendela 4 detik (padding nol), 40 MFCC, rata-rata dan simpangan baku (80 fitur). Rekaman hingga 30 detik dipecah per 4 detik, probabilitas dirata-ratakan. Rekaman < 0,5 detik ditolak. `tests/test_model_integration.py` membandingkan dengan kode referensi dari notebook.
- **Format model**: API memuat `.joblib` scikit-learn. Model final yang dipakai: `rf_final.joblib` (Random Forest) dan `label_encoder.joblib`. Cara memasang:
  1. Unduh keduanya dari Google Drive (`PDTT/model/`).
  2. Salin `rf_final.joblib` menjadi `models/best_model.joblib` dan `label_encoder.joblib` menjadi `models/label_encoder.joblib` (file `*.joblib` tidak di-commit).
  3. Versi scikit-learn lokal harus sama dengan Colab (`import sklearn; print(sklearn.__version__)` di Colab, lalu `python -m pip install scikit-learn==<versi>`). Jika berbeda, API membalas 503 dengan pesan yang jelas.
  4. Restart uvicorn; `GET /health` harus menampilkan `"model": "random_forest"` dan 5 kelas.
  Model CNN tidak dipakai di API (akurasi setara, lebih lambat); hasilnya tetap dilaporkan sebagai pembanding.
- **Level dB**: metode API (A-weighting + `CALIBRATION_OFFSET_DB`) berbeda dengan `predict_kebisingan.py` (RMS tanpa A-weighting, offset 90). Pakai satu metode saja di laporan. Klip UrbanSound8K punya gain acak, jadi dB hanya bermakna untuk rekaman lapangan.
- Daftar kelas final (4 sampai 6 kelas) dan nama kelas persisnya (atur lewat `CLASSES` di `.env` selama model masih stub).
