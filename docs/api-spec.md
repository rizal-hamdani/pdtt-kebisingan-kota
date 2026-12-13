# Spesifikasi API

Base URL lokal: `http://localhost:8000`. Dokumentasi interaktif (Swagger) otomatis tersedia di `/docs`.

## Autentikasi

Semua endpoint kecuali `/`, `/health`, dan `/docs` memerlukan header:

```
X-API-Key: <nilai API_KEY di .env>
```

Tanpa header atau dengan kunci salah, respons `401`.

> Catatan untuk antarmuka: kunci ini terlihat oleh siapa pun yang membuka kode frontend. Untuk tugas kuliah dan demo lokal cukup, tetapi jangan dipakai untuk produksi publik.

## Format galat

Semua galat berbentuk `{"detail": "pesan"}`.

| Kode | Arti |
|---|---|
| 400 | Ekstensi tidak diizinkan, file kosong, atau bukan audio yang valid |
| 401 | API key tidak ada atau salah |
| 413 | File melebihi `MAX_UPLOAD_MB` |
| 422 | Parameter query/form tidak valid (mis. `limit=1000`) |
| 500 | `API_KEY` belum dikonfigurasi di server |
| 503 | Database tidak dapat dihubungi |

## POST /predict

Unggah satu file audio, dapatkan prediksi kelas, dan simpan hasilnya.

**Request**: `multipart/form-data`

| Field | Tipe | Wajib | Keterangan |
|---|---|---|---|
| `file` | file | ya | `.wav`, `.mp3`, atau `.flac`, maksimal `MAX_UPLOAD_MB` (bawaan 10 MB). Hanya 30 detik pertama yang diproses. |
| `true_label` | string | tidak | Label asli bila diketahui (untuk data berlabel) |
| `location_name` | string | tidak | Nama lokasi rekaman |

Contoh:

```bash
curl -X POST http://localhost:8000/predict \
  -H "X-API-Key: kunci-rahasia" \
  -F "file=@rekaman_01.wav" \
  -F "location_name=Perempatan Renon"
```

**Response 200**

```json
{
  "id": "665f1c2e9a1b2c3d4e5f6a7b",
  "filename": "rekaman_01.wav",
  "predicted_class": "siren",
  "confidence": 0.91,
  "probabilities": {"siren": 0.91, "car_horn": 0.05, "drilling": 0.04},
  "model_name": "random_forest",
  "model_version": "v1",
  "duration_s": 5.0,
  "processing_time_ms": 214.5,
  "created_at": "2026-12-13T08:30:00Z"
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
      "predicted_class": "siren",
      "confidence": 0.91,
      "model_name": "random_forest",
      "processing_time_ms": 214.5,
      "created_at": "2026-12-13T08:30:00Z"
    }
  ]
}
```

## GET /stats

Statistik agregat seluruh rekaman.

| Query | Tipe | Bawaan | Keterangan |
|---|---|---|---|
| `days` | int | 30 | Rentang hari untuk `per_day` (1 sampai 365) |

**Response 200**

```json
{
  "total_recordings": 134,
  "avg_confidence": 0.8123,
  "avg_processing_time_ms": 231.4,
  "per_class": [{"class": "siren", "count": 40, "avg_confidence": 0.88}],
  "per_day": [{"date": "2026-12-13", "count": 12}],
  "per_model": [
    {"model": "random_forest", "count": 134, "avg_confidence": 0.81, "avg_processing_time_ms": 231.4}
  ]
}
```

Saat belum ada data: `total_recordings` bernilai 0, `avg_*` bernilai `null`, dan daftar kosong.

## GET /health

Tanpa autentikasi. Untuk memeriksa apakah API, database, dan model siap.

```json
{"status": "ok", "database": "ok", "model": "stub", "model_version": "v0"}
```

`database` bernilai `"error"` bila MongoDB tidak terhubung.

## Log permintaan

Setiap permintaan (termasuk yang ditolak 401) dicatat di koleksi `request_logs`: metode, path, kode status, durasi, IP, dan waktu. Pencatatan dilakukan setelah respons terkirim sehingga tidak memperlambat klien. Log otomatis terhapus setelah 30 hari.

## Hal yang masih perlu disepakati tim

- **Fitur MFCC** (`api/features.py`): 40 koefisien, sample rate 22050 Hz, rata-rata dan simpangan baku per koefisien. Harus sama persis dengan yang dipakai Gek Indah dan Indira saat melatih, kalau tidak prediksinya salah tanpa pesan galat.
- **Format model**: API saat ini memuat file `.joblib` berisi estimator scikit-learn dengan `predict_proba` dan `classes_`. Model CNN membutuhkan pemuat tersendiri.
- Daftar lima kelas final dan nama kelas persisnya.
