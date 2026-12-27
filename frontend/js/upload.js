// Halaman unggah: pilih audio, isi lokasi dan waktu rekam, kirim ke /predict, tampilkan hasil.
const uploadForm = document.getElementById("upload-form");
const fileInput = document.getElementById("file-input");
const labelSelect = document.getElementById("true-label");
const locationInput = document.getElementById("location-name");
const recordedAtInput = document.getElementById("recorded-at");
const submitBtn = document.getElementById("submit-btn");
const uploadMessage = document.getElementById("upload-message");
const resultBox = document.getElementById("result");
const preview = document.getElementById("audio-preview");

function showMessage(text, type) {
  uploadMessage.textContent = text;
  uploadMessage.className = `message ${type}`; // "error" atau "info"
}

// Pemeriksaan di browser (API tetap memeriksa ulang di sisi server).
function validateFile(file) {
  const ext = file.name.includes(".") ? file.name.split(".").pop().toLowerCase() : "";
  if (!CONFIG.ALLOWED_EXTENSIONS.includes(ext)) {
    return `Format .${ext || "?"} tidak didukung. Gunakan: ${CONFIG.ALLOWED_EXTENSIONS.join(", ")}.`;
  }
  if (file.size > CONFIG.MAX_UPLOAD_MB * 1024 * 1024) {
    return `Ukuran file melebihi ${CONFIG.MAX_UPLOAD_MB} MB.`;
  }
  if (file.size === 0) return "File kosong.";
  return null;
}

fileInput.addEventListener("change", () => {
  const file = fileInput.files[0];
  resultBox.hidden = true;
  uploadMessage.textContent = "";
  if (!file) {
    preview.hidden = true;
    return;
  }
  const problem = validateFile(file);
  if (problem) {
    showMessage(problem, "error");
    preview.hidden = true;
    return;
  }
  preview.src = URL.createObjectURL(file); // putar audio sebelum diunggah
  preview.hidden = false;
});

function renderResult(r) {
  document.getElementById("res-class").textContent = r.predicted_class;
  document.getElementById("res-confidence").textContent = `${(r.confidence * 100).toFixed(1)}%`;
  document.getElementById("res-model").textContent = `${r.model_name} ${r.model_version}`;
  document.getElementById("res-time").textContent = `${r.processing_time_ms} ms`;
  document.getElementById("res-level").textContent = r.level_db.toFixed(1);
  document.getElementById("res-limit").textContent = r.noise_limit_db;
  const badge = document.getElementById("res-status");
  badge.textContent = r.status === "bising" ? "BISING" : "NORMAL";
  badge.className = `badge ${r.status}`;
  document.getElementById("res-stub").hidden = r.model_name !== "stub";

  const bars = document.getElementById("res-probs");
  bars.replaceChildren();
  const sorted = Object.entries(r.probabilities).sort((a, b) => b[1] - a[1]);
  for (const [name, p] of sorted) {
    const row = document.createElement("div");
    row.className = "bar-row";
    const label = document.createElement("span");
    label.textContent = name;
    const track = document.createElement("div");
    track.className = "bar-track";
    const fill = document.createElement("div");
    fill.className = "bar-fill";
    fill.style.width = `${(p * 100).toFixed(1)}%`;
    track.appendChild(fill);
    const value = document.createElement("span");
    value.textContent = `${(p * 100).toFixed(1)}%`;
    row.append(label, track, value);
    bars.appendChild(row);
  }
  resultBox.hidden = false;
}

uploadForm.addEventListener("submit", async (event) => {
  event.preventDefault(); // cegah halaman dimuat ulang
  const file = fileInput.files[0];
  if (!file) return showMessage("Pilih file audio terlebih dahulu.", "error");
  const problem = validateFile(file);
  if (problem) return showMessage(problem, "error");
  if (!locationInput.value.trim()) return showMessage("Isi lokasi rekaman.", "error");
  if (!recordedAtInput.value) return showMessage("Isi waktu rekam.", "error");

  submitBtn.disabled = true;
  showMessage("Memproses... (permintaan pertama bisa lebih lama)", "info");
  resultBox.hidden = true;
  try {
    const result = await api.predict(file, {
      trueLabel: labelSelect.value,
      locationName: locationInput.value.trim(),
      recordedAt: recordedAtInput.value,
    });
    uploadMessage.textContent = "";
    renderResult(result);
    loadDashboard(); // segarkan dashboard agar rekaman baru langsung tampil
  } catch (err) {
    showMessage(err.message, "error");
  } finally {
    submitBtn.disabled = false; // selalu aktifkan lagi tombolnya
  }
});
