# Spesifikasi API (Draf)

Base URL lokal: `http://localhost:8000`

Header untuk semua endpoint: `X-API-Key: <API_KEY>`

## POST /predict

Unggah satu file audio dan dapatkan prediksi kelas.

**Request**: `multipart/form-data`

| Field | Tipe | Keterangan |
|---|---|---|
| `file` | file | Audio `.wav`/`.mp3`/`.flac`, maksimal 10 MB |
| `model` | string (opsional) | `rf`, `svm`, atau `cnn` (default: model terbaik) |

**Response 200**

```json
{
  "id": "665f1c...",
  "filename": "rekaman_01.wav",
  "predicted_class": "car_horn",
  "confidence": 0.91,
  "model": "cnn",
  "processing_time_ms": 320,
  "created_at": "2026-12-10T12:00:00Z"
}
```

**Error**: `400` (file tidak valid), `413` (file terlalu besar), `401` (API key salah).

## GET /recordings

Daftar rekaman dan hasil prediksinya.

**Query**: `page` (default 1), `limit` (default 20), `class` (opsional)

**Response 200**

```json
{
  "page": 1,
  "limit": 20,
  "total": 134,
  "items": [
    {
      "id": "665f1c...",
      "filename": "rekaman_01.wav",
      "predicted_class": "car_horn",
      "confidence": 0.91,
      "created_at": "2026-12-10T12:00:00Z"
    }
  ]
}
```

## GET /stats

Statistik agregat dari koleksi rekaman.

**Response 200**

```json
{
  "total_recordings": 134,
  "per_class": [
    {"class": "car_horn", "count": 40, "avg_confidence": 0.88}
  ],
  "per_day": [
    {"date": "2026-12-10", "count": 12}
  ]
}
```

## Catatan untuk Didiskusikan Tim

- Daftar lima kelas final (dari Gek Indah).
- Format output model: label dan skor per kelas (dari Indira).
- Apakah dashboard butuh endpoint tambahan.
