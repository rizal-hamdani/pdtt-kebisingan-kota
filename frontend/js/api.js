// Semua komunikasi dengan API ada di file ini.

// API key disimpan di browser pengguna (localStorage); cadangannya di memori
// bila localStorage diblokir.
let memoryKey = "";
function getApiKey() {
  try {
    return localStorage.getItem("apiKey") || memoryKey;
  } catch (_) {
    return memoryKey;
  }
}
function setApiKey(key) {
  memoryKey = key;
  try {
    localStorage.setItem("apiKey", key);
  } catch (_) {
    /* abaikan: tetap tersimpan di memori */
  }
}

async function apiRequest(path, options = {}) {
  let response;
  try {
    response = await fetch(CONFIG.API_URL + path, {
      ...options,
      // Jangan menulis header Content-Type sendiri untuk unggahan file:
      // browser mengisinya otomatis (beserta boundary-nya).
      headers: { "X-API-Key": getApiKey(), ...(options.headers || {}) },
    });
  } catch (err) {
    throw new Error("Tidak dapat terhubung ke API. Pastikan server berjalan dan alamatnya benar.");
  }

  if (!response.ok) {
    let message = `Terjadi kesalahan (kode ${response.status})`;
    if (response.status === 401) {
      message = "API key salah atau belum diisi. Isi pada kolom API key di bagian atas halaman.";
    } else {
      try {
        const body = await response.json();
        if (typeof body.detail === "string") message = body.detail; // pesan dari API
      } catch (_) {
        /* respons bukan JSON, pakai pesan bawaan */
      }
    }
    const error = new Error(message);
    error.status = response.status;
    throw error;
  }
  return response.json();
}

const api = {
  predict(file, { trueLabel = "", locationName = "", recordedAt = "" } = {}) {
    const form = new FormData();
    form.append("file", file);
    if (trueLabel) form.append("true_label", trueLabel);
    if (locationName) form.append("location_name", locationName);
    if (recordedAt) form.append("recorded_at", recordedAt); // "2026-12-14T10:30" = waktu setempat
    return apiRequest("/predict", { method: "POST", body: form });
  },
  recordings({ page = 1, limit = 10, cls = "", location = "", status = "" } = {}) {
    const params = new URLSearchParams({ page, limit });
    if (cls) params.set("class", cls);
    if (location) params.set("location", location);
    if (status) params.set("status", status);
    return apiRequest(`/recordings?${params}`);
  },
  stats(days = 30) {
    return apiRequest(`/stats?days=${days}`);
  },
  health() {
    return apiRequest("/health");
  },
};
