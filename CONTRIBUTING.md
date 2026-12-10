# Panduan Kontribusi

## Branch

- `main`: selalu dalam kondisi berjalan. Jangan push langsung.
- `dev`: tempat penggabungan pekerjaan sebelum masuk `main`.
- Branch fitur dibuat dari `dev` dengan format `<bidang>/<deskripsi-singkat>`:
  - `data/ekstraksi-mfcc`
  - `model/cnn-melspec`
  - `api/endpoint-predict`
  - `docs/readme-update`

## Commit

Gunakan pesan singkat dan jelas dengan awalan:

- `feat:` fitur baru
- `fix:` perbaikan bug
- `docs:` perubahan dokumentasi
- `refactor:` perapian kode tanpa ubah perilaku
- `test:` pengujian

Contoh: `feat: tambah endpoint GET /stats`

## Pull Request

1. Pastikan kode berjalan di lokal.
2. Buka Pull Request ke `dev`.
3. Minta minimal satu anggota lain untuk meninjau.
4. Gabungkan setelah disetujui.

## Aturan Penting

- Jangan commit file `.env`, kunci API, atau kredensial database.
- Jangan commit data audio dan model berukuran besar. Simpan di Google Drive dan tulis tautannya di `docs/`.
- Tulis di README bila ada langkah setup baru.
