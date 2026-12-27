# Antarmuka Web

Halaman unggah dan dashboard dibuat dengan HTML, CSS, dan JavaScript biasa (tanpa framework dan tanpa proses build). Berkasnya dilayani langsung oleh API, sehingga seluruh sistem berjalan dengan satu perintah.

## Menjalankan

```powershell
python -m uvicorn api.main:app --reload
```

Buka `http://localhost:8000/app/`, isi **API key** (nilai `API_KEY` di `.env`) pada kolom di bagian atas, lalu klik Simpan. Key disimpan di browser sehingga tidak perlu diisi ulang.

Alamat lain: `http://localhost:8000/docs` (Swagger) dan `http://localhost:8000/health`.

## Struktur

```
frontend/
├── index.html            # struktur halaman (unggah, dashboard, per lokasi, daftar rekaman)
├── css/style.css         # tampilan (responsif sampai lebar ponsel)
├── vendor/               # Chart.js 4.4.1 lokal, jadi tetap jalan tanpa internet
└── js/
    ├── config.js         # alamat API dan batas unggahan (tanpa rahasia)
    ├── api.js            # semua panggilan ke API dan penanganan galat
    ├── upload.js         # bagian unggah dan hasil prediksi
    ├── dashboard.js      # kartu statistik, grafik, tabel, filter, paginasi
    └── main.js           # titik awal: ambil kelas dari /health, muat dashboard
```

Urutan `<script>` di `index.html` penting; jangan diubah.

## Cara kerja singkat

- **Daftar kelas** tidak ditulis manual. `main.js` mengambilnya dari `GET /health`, sehingga selalu sama dengan kelas milik model (atau kelas sementara saat model masih stub).
- **API key** tidak ada di kode. Pengguna mengisinya di halaman; `api.js` menyertakannya sebagai header `X-API-Key` pada setiap permintaan.
- **Unggahan** dikirim sebagai `FormData`. Header `Content-Type` tidak boleh ditulis manual karena browser mengisinya beserta boundary yang benar.
- **Keamanan tampilan**: teks dari API dimasukkan dengan `textContent`, bukan `innerHTML`, agar nama file berisi karakter aneh tidak dapat menyisipkan kode HTML.
- **Lokasi dan waktu rekam** wajib diisi di formulir unggah. Lokasi memakai daftar saran (`datalist`) dari lokasi yang sudah ada agar penulisannya seragam. Waktu rekam bawaannya sekarang dan tidak boleh di masa depan; dikirim sebagai waktu setempat (WITA).
- **Hasil analisis** menampilkan sumber suara, level dB(A), dan status BISING/NORMAL. Nilai dB adalah perkiraan (lihat bagian metode di `docs/api-spec.md`).
- **Bagian "Per Lokasi"** menampilkan tabel ringkasan (rata-rata dB, persen bising, jam paling bising, sumber dominan, prioritas), daftar rekomendasi, dan grafik level rata-rata per jam dengan garis ambang. Semua dihitung API (`per_location` di `/stats`); antarmuka hanya menampilkan.
- **Waktu** dari API berformat UTC dan ditampilkan dalam zona waktu dari `/stats` (bawaan Asia/Makassar).
- **Banner kuning** di atas halaman muncul saat model masih `stub` (prediksi palsu) atau database tidak terhubung. Banner ini hilang otomatis setelah model asli terpasang.

## Pengembangan dengan Live Server

Halaman juga bisa dibuka lewat Live Server (port 5500). `config.js` otomatis mengarahkan permintaan ke `http://localhost:8000`. Pastikan `CORS_ORIGINS` di `.env` memuat alamat yang tampil di bar browser (`localhost` dan `127.0.0.1` dianggap berbeda), lalu restart API.

## Masalah umum

| Gejala | Solusi |
|---|---|
| "API key salah atau belum diisi" | Isi kolom API key di bagian atas halaman, sama persis dengan `API_KEY` di `.env` |
| "Tidak dapat terhubung ke API" | API belum dijalankan, atau alamat di `config.js` salah |
| "Database tidak dapat dihubungi" | Periksa `MONGODB_URI` dan IP Access List di Atlas |
| Perubahan kode tidak terlihat | Tekan Ctrl+Shift+R |
| Pilihan label kosong | API belum berjalan, atau `/health` gagal. Buka `/health` di browser |

Alat bantu paling berguna: F12, tab **Network** (lihat status dan respons tiap permintaan) dan tab **Console**.
