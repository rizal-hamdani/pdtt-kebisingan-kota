# Desain Database MongoDB (Draf)

Database: `kebisingan_kota`

## Koleksi `recordings`

| Field | Tipe | Keterangan |
|---|---|---|
| `_id` | ObjectId | ID otomatis |
| `filename` | string | Nama file audio |
| `source` | string | `urbansound8k` atau `field` |
| `duration_s` | number | Durasi detik |
| `true_label` | string/null | Label asli (jika ada) |
| `predicted_class` | string | Hasil prediksi |
| `confidence` | number | 0 sampai 1 |
| `model` | string | `rf`, `svm`, atau `cnn` |
| `processing_time_ms` | number | Waktu inferensi |
| `created_at` | date | Waktu data dibuat |

## Koleksi `models` (opsional)

Versi model, tanggal latih, akurasi, presisi, recall, F1.

## Koleksi `logs` (opsional)

Log request dari middleware: metode, path, status, durasi, waktu.

## Pipeline agregasi untuk `/stats`

```js
db.recordings.aggregate([
  { $group: { _id: "$predicted_class", count: { $sum: 1 }, avg_confidence: { $avg: "$confidence" } } },
  { $sort: { count: -1 } }
])
```

Indeks yang disarankan: `created_at`, `predicted_class`.
