# Desain Database MongoDB

Database: `kebisingan_kota` (nama dapat diubah lewat `MONGODB_DB` di `.env`).

Alasan memakai MongoDB: tiap rekaman membawa metadata dan hasil prediksi yang bentuknya bisa bertambah (probabilitas per kelas, lokasi, versi model), sehingga dokumen fleksibel lebih cocok daripada tabel kaku. Struktur dijaga lewat validator JSON Schema di tingkat koleksi.

## Gambaran Koleksi

| Koleksi | Fungsi | Ditulis oleh |
|---|---|---|
| `recordings` | Satu dokumen per rekaman audio beserta hasil prediksinya | `POST /predict`, skrip impor data |
| `models` | Daftar model terlatih dan metriknya | Indira (lewat skrip/endpoint admin) |
| `request_logs` | Log permintaan API dari middleware | Middleware (tugas No. 13) |

## Koleksi `recordings`

| Field | Tipe | Wajib | Keterangan |
|---|---|---|---|
| `_id` | ObjectId | otomatis | |
| `filename` | string | ya | Nama file asli |
| `source` | string | ya | `urbansound8k`, `field`, `upload` (unggahan lewat API/dashboard), atau `dummy` (data contoh pengembangan) |
| `duration_s` | double | ya | Durasi dalam detik |
| `sample_rate` | int | tidak | Hz |
| `file_size_bytes` | int | tidak | |
| `true_label` | string atau null | tidak | Label asli, hanya ada untuk data berlabel |
| `predicted_class` | string | ya | Kelas hasil prediksi |
| `confidence` | double | ya | 0 sampai 1 |
| `probabilities` | object | tidak | Skor tiap kelas, mis. `{"siren": 0.91, "car_horn": 0.04}` |
| `model_name` | string | ya | `random_forest`, `svm`, `cnn`, atau `stub` (prediksi palsu sebelum model asli ada) |
| `model_version` | string | tidak | Mis. `v1` |
| `processing_time_ms` | double | tidak | Waktu ekstraksi fitur dan inferensi |
| `level_db` | double | tidak | Perkiraan level kebisingan dB(A), 0 sampai 140 (lihat catatan di bawah) |
| `noise_limit_db` | double | tidak | Ambang "bising" yang berlaku saat data disimpan |
| `status` | string | tidak | `normal` atau `bising` (`level_db` >= `noise_limit_db`) |
| `location` | object | tidak | `{"name": "Pasar Badung", "key": "pasar badung"}`. `key` = huruf kecil untuk pencocokan; penulisan berbeda disatukan ke nama pertama yang tercatat |
| `recorded_at` | date | tidak | Waktu rekaman diambil (UTC). Jika kosong, dashboard memakai `created_at` |
| `created_at` | date | ya | Waktu dokumen disimpan |

Contoh dokumen:

```json
{
  "filename": "lapangan_017.wav",
  "source": "field",
  "duration_s": 5.0,
  "sample_rate": 22050,
  "true_label": "siren",
  "predicted_class": "siren",
  "confidence": 0.93,
  "probabilities": {"siren": 0.93, "car_horn": 0.04, "drilling": 0.03},
  "model_name": "cnn",
  "model_version": "v1",
  "processing_time_ms": 214.5,
  "level_db": 78.4,
  "noise_limit_db": 70.0,
  "status": "bising",
  "location": {"name": "Perempatan Renon", "key": "perempatan renon"},
  "recorded_at": "2026-12-10T02:30:00Z",
  "created_at": "2026-12-10T04:12:00Z"
}
```

Catatan: semua waktu disimpan dalam UTC. Jam untuk dashboard dihitung dalam zona waktu setempat (`APP_TIMEZONE`, bawaan `Asia/Makassar`). `noise_limit_db` ikut disimpan supaya data lama tetap bisa dipahami bila ambang di `.env` diubah kemudian.

Keputusan desain: hasil prediksi disimpan di dalam dokumen rekaman (embedded), bukan di koleksi terpisah. Setiap rekaman hanya diprediksi satu kali per unggahan, dan sebagian besar kueri (`/recordings`, `/stats`) membutuhkan keduanya sekaligus, jadi tidak perlu `join`. Kalau nanti satu rekaman perlu dibandingkan di banyak model, bagian prediksi bisa dipisah menjadi koleksi `predictions`.

## Koleksi `models`

| Field | Tipe | Keterangan |
|---|---|---|
| `name` | string | `random_forest`, `svm`, `cnn` |
| `version` | string | Mis. `v1` |
| `classes` | array of string | Urutan kelas pada output model |
| `metrics` | object | `accuracy`, `precision`, `recall`, `f1` |
| `train_time_s` | double | Waktu pelatihan |
| `inference_time_ms` | double | Rata-rata waktu inferensi |
| `is_active` | bool | Model yang dipakai `/predict` |
| `created_at` | date | |

## Koleksi `request_logs`

| Field | Tipe | Keterangan |
|---|---|---|
| `method` | string | GET, POST |
| `path` | string | Mis. `/predict` |
| `status_code` | int | |
| `duration_ms` | double | |
| `client_ip` | string | |
| `error` | string | Pesan galat bila ada |
| `created_at` | date | |

Log otomatis terhapus setelah 30 hari (indeks TTL) agar database tidak membengkak.

## Indeks

| Koleksi | Indeks | Tujuan |
|---|---|---|
| `recordings` | `created_at` (turun) | Daftar terbaru untuk `GET /recordings` |
| `recordings` | `predicted_class` + `created_at` (turun) | Filter per kelas |
| `recordings` | `source` | Pisahkan data lapangan dan unggahan |
| `recordings` | `location.key` + `created_at` (turun) | Filter per lokasi |
| `models` | `name` + `version` (unik) | Cegah versi ganda |
| `request_logs` | `created_at` (TTL 30 hari) | Hapus log lama otomatis |

## Pipeline Agregasi

Semua ada di `api/pipelines.py`.

| Fungsi | Dipakai oleh | Hasil |
|---|---|---|
| `overview()` | `/stats` | Total rekaman, rata-rata confidence, rata-rata waktu proses, rata-rata dB, jumlah bising |
| `per_class()` | `/stats` | Jumlah dan rata-rata confidence per kelas prediksi |
| `per_day(days)` | `/stats` | Jumlah rekaman per hari |
| `per_model()` | `/stats`, dashboard | Perbandingan jumlah dan confidence tiap model |
| `per_location(tz)` | `/stats`, dashboard per lokasi | Per lokasi: jumlah, rata-rata dan maksimum dB, persen bising, sumber dominan, profil rata-rata dB per jam, jam paling bising |
| `confusion_pairs()` | dashboard | Pasangan (label asli, prediksi) beserta jumlahnya, untuk matriks konfusi data berlabel |

### Cara `per_location` menentukan hasilnya

- **Jam paling bising**: jam (zona waktu setempat) dengan rata-rata dB tertinggi, hanya dari jam yang punya minimal 3 rekaman. Rata-rata dari 1 sampai 2 rekaman mudah melonjak sehingga tidak layak dipilih. Jika tidak ada jam yang cukup, semua jam dipertimbangkan, dan jumlah rekamannya ditampilkan (`noisiest_hour_count`) agar pembaca tahu seberapa andal hasilnya.
- **Sumber dominan**: kelas prediksi terbanyak di lokasi itu; jika seri, urutan abjad.
- Rekaman tanpa lokasi atau tanpa `level_db` tidak ikut dihitung.

## Cara Membuat Database

```bash
python -m scripts.init_db        # buat koleksi, validator, dan indeks
python -m scripts.seed_dummy     # isi data contoh (opsional, untuk pengembangan)
```

Setelah ada perubahan skema (mis. field baru), jalankan `init_db` lagi: validator koleksi diperbarui tanpa menghapus data.

Data contoh bertanda `source: "dummy"`, berlokasi di tiga tempat, dengan jam ramai dan level dB yang berbeda agar dashboard per lokasi bisa dicoba. Untuk mengganti data contoh lama dengan yang baru, jalankan `python -m scripts.seed_dummy --reset` (hanya menghapus data `dummy`, data asli aman). Tanpa `--reset`, skrip menolak berjalan bila `recordings` sudah berisi data, kecuali memakai `--force`.
