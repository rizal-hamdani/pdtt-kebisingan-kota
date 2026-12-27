// Titik awal: ambil status dan daftar kelas dari API, isi pilihan, lalu muat dashboard.
const keyForm = document.getElementById("key-form");
const keyInput = document.getElementById("key-input");
const statusBanner = document.getElementById("status-banner");

function fillClassSelects(classes) {
  for (const select of [document.getElementById("true-label"), document.getElementById("filter-class")]) {
    const selected = select.value;
    while (select.options.length > 1) select.remove(1); // sisakan pilihan pertama
    for (const c of classes) {
      const opt = document.createElement("option");
      opt.value = c;
      opt.textContent = c;
      select.appendChild(opt);
    }
    select.value = selected;
  }
}

function showStatus(health) {
  const notes = [];
  if (health.database !== "ok") notes.push("Database tidak terhubung.");
  if (health.model === "stub") notes.push("Mode pengembangan: model masih sementara (stub), hasil prediksi bersifat palsu.");
  statusBanner.textContent = notes.join(" ");
  statusBanner.hidden = notes.length === 0;
}

// Nilai bawaan kolom waktu rekam: sekarang (waktu setempat), dan tidak boleh melewati sekarang.
function setRecordedAtDefault() {
  const now = new Date();
  now.setMinutes(now.getMinutes() - now.getTimezoneOffset());
  const value = now.toISOString().slice(0, 16); // yyyy-MM-ddTHH:mm
  const input = document.getElementById("recorded-at");
  input.value = value;
  input.max = value;
}

async function init() {
  setRecordedAtDefault();
  keyInput.value = getApiKey();
  try {
    const health = await api.health();
    fillClassSelects(health.classes || []);
    showStatus(health);
  } catch (err) {
    statusBanner.textContent = err.message;
    statusBanner.hidden = false;
  }
  loadDashboard();
}

keyForm.addEventListener("submit", (event) => {
  event.preventDefault();
  setApiKey(keyInput.value.trim());
  loadDashboard();
});

init();
