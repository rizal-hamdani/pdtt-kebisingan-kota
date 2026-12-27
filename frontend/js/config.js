// Pengaturan antarmuka. Tidak berisi rahasia, jadi boleh di-commit.
// API key TIDAK ditulis di sini: pengguna mengisinya lewat kolom "API key" di halaman.
const CONFIG = {
  // Jika halaman dibuka dari API sendiri (http://localhost:8000/app/) pakai alamat yang sama.
  // Jika dibuka dari tempat lain (mis. Live Server di port 5500), arahkan ke API di port 8000.
  API_URL: location.port === "8000" ? "" : "http://localhost:8000",
  MAX_UPLOAD_MB: 10,
  ALLOWED_EXTENSIONS: ["wav", "mp3", "flac"],
};
