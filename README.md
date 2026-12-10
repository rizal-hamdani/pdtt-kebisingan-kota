# Klasifikasi Sumber Kebisingan Kota

Proyek kelompok PDTT (Kasus 6): sistem klasifikasi sumber kebisingan kota berbasis audio menggunakan dataset UrbanSound8K dan rekaman lapangan, dengan model Random Forest/SVM (fitur MFCC) dan CNN (mel-spectrogram), dilengkapi REST API, basis data MongoDB, dan dashboard.

## Anggota Kelompok

| Anggota | NIM | Bidang utama |
|---|---|---|
| Gek Indah | 230030315 | Data, fitur, dan antarmuka |
| Indira | 230030825 | Model dan evaluasi |
| Rizal Hamdani | 230030347 | Basis data, API, dan dokumentasi |

## Struktur Repositori

```
.
├── api/            # REST API (endpoint, middleware, koneksi database)
├── data/           # Data mentah, rekaman lapangan, hasil preprocessing (tidak di-commit)
├── models/         # Model terlatih (tidak di-commit jika besar)
├── notebooks/      # Eksperimen dan analisis
├── frontend/       # Halaman unggah dan dashboard
├── docs/           # Spesifikasi API, desain database, bahan laporan
├── tests/          # Pengujian
├── .env.example    # Contoh variabel lingkungan
├── requirements.txt
└── README.md
```

## Cara Menjalankan (Setup Awal)

1. Clone repositori
   ```bash
   git clone https://github.com/rizal-hamdani/pdtt-kebisingan-kota.git
   cd pdtt-kebisingan-kota
   ```
2. Buat virtual environment dan pasang dependensi
   ```bash
   python -m venv venv
   source venv/bin/activate        # Windows: venv\Scripts\activate
   pip install -r requirements.txt
   ```
3. Salin konfigurasi lingkungan
   ```bash
   cp .env.example .env            # lalu isi nilai sesuai kebutuhan
   ```
4. Jalankan API (setelah dibuat)
   ```bash
   uvicorn api.main:app --reload
   ```

## Endpoint API (Rencana)

| Metode | Endpoint | Fungsi |
|---|---|---|
| POST | `/predict` | Unggah audio dan dapatkan prediksi kelas |
| GET | `/recordings` | Daftar rekaman beserta hasil prediksi |
| GET | `/stats` | Statistik agregat (jumlah per kelas, rata-rata confidence, dll.) |

Detail request/response ada di [docs/api-spec.md](docs/api-spec.md).

## Kelas yang Digunakan

Lima kelas UrbanSound8K (akan diisi setelah dipilih tim): `TBD`

## Pembagian Tahap

- **M2**: Data, fitur, pelatihan model, desain database
- **M3**: API, middleware, antarmuka, integrasi model
- **M4**: Laporan, artikel jurnal, presentasi

## Alur Kerja Git

Lihat [CONTRIBUTING.md](CONTRIBUTING.md).

## Status Proyek

- [ ] Repositori dan struktur awal
- [ ] Desain koleksi MongoDB
- [ ] Data dan fitur
- [ ] Model dan evaluasi
- [ ] REST API
- [ ] Antarmuka dan dashboard
- [ ] Laporan dan artikel
