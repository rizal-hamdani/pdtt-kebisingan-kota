// Dashboard: statistik, grafik, ringkasan per lokasi (dengan rekomendasi), dan tabel rekaman.
let classChart = null;
let dayChart = null;
let hourChart = null;
let locations = [];
let noiseLimit = 70;
let appTimezone = "Asia/Makassar";
let currentPage = 1;
const PAGE_SIZE = 10;

const dashMessage = document.getElementById("dash-message");
const filterClass = document.getElementById("filter-class");
const filterLocation = document.getElementById("filter-location");
const filterStatus = document.getElementById("filter-status");
const hourLocation = document.getElementById("hour-location");

const PRIORITY_LABEL = { tinggi: "Tinggi", sedang: "Sedang", rendah: "Rendah", data_kurang: "Data kurang" };

function fmt(value, digits = 2) {
  return value === null || value === undefined ? "-" : Number(value).toFixed(digits);
}

function hourText(h) {
  return h === null || h === undefined ? "-" : `${String(h).padStart(2, "0")}.00-${String(h).padStart(2, "0")}.59`;
}

function cell(text) {
  const td = document.createElement("td");
  td.textContent = text; // textContent aman dari injeksi HTML
  return td;
}

function badgeCell(kind, text) {
  const td = document.createElement("td");
  const span = document.createElement("span");
  span.className = `badge ${kind}`;
  span.textContent = text;
  td.appendChild(span);
  return td;
}

function drawChart(existing, canvasId, type, labels, values, title) {
  if (existing) existing.destroy(); // wajib, kalau tidak grafik lama menumpuk
  return new Chart(document.getElementById(canvasId), {
    type,
    data: { labels, datasets: [{ label: title, data: values, backgroundColor: "#3b82f6", borderColor: "#3b82f6" }] },
    options: { plugins: { legend: { display: false } }, scales: { y: { beginAtZero: true, ticks: { precision: 0 } } } },
  });
}

// Isi ulang pilihan <select> sambil mempertahankan pilihan yang sedang aktif.
function fillSelect(select, values, keepFirst) {
  const selected = select.value;
  while (select.options.length > (keepFirst ? 1 : 0)) select.remove(keepFirst ? 1 : 0);
  for (const v of values) {
    const opt = document.createElement("option");
    opt.value = v;
    opt.textContent = v;
    select.appendChild(opt);
  }
  if (values.includes(selected)) select.value = selected;
}

function drawHourChart() {
  if (hourChart) hourChart.destroy();
  const loc = locations.find((l) => l.location === hourLocation.value);
  const avg = Array(24).fill(null);
  const counts = Array(24).fill(0);
  if (loc) for (const h of loc.hourly) { avg[h.hour] = h.avg_level_db; counts[h.hour] = h.count; }
  hourChart = new Chart(document.getElementById("chart-hour"), {
    data: {
      labels: Array.from({ length: 24 }, (_, i) => String(i).padStart(2, "0")),
      datasets: [
        {
          type: "bar",
          label: "Rata-rata dB(A)",
          data: avg,
          backgroundColor: avg.map((v) => (v !== null && v >= noiseLimit ? "#dc2626" : "#3b82f6")),
        },
        {
          type: "line",
          label: `Ambang ${noiseLimit} dB(A)`,
          data: Array(24).fill(noiseLimit),
          borderColor: "#6b7280",
          borderDash: [6, 4],
          pointRadius: 0,
        },
      ],
    },
    options: {
      scales: { y: { suggestedMin: 30, title: { display: true, text: "dB(A)" } }, x: { title: { display: true, text: `Jam (${appTimezone})` } } },
      plugins: {
        tooltip: { callbacks: { afterLabel: (ctx) => (ctx.datasetIndex === 0 ? `Jumlah rekaman: ${counts[ctx.dataIndex]}` : "") } },
      },
    },
  });
}

function renderLocations(s) {
  locations = s.per_location;
  noiseLimit = s.noise_limit_db;
  appTimezone = s.timezone || appTimezone;
  document.getElementById("limit-note").textContent = noiseLimit;

  const names = locations.map((l) => l.location);
  fillSelect(hourLocation, names, false);
  fillSelect(filterLocation, names, true);
  const list = document.getElementById("location-list");
  list.replaceChildren();
  for (const n of names) {
    const opt = document.createElement("option");
    opt.value = n;
    list.appendChild(opt);
  }

  const body = document.getElementById("loc-body");
  body.replaceChildren();
  const reco = document.getElementById("reco-list");
  reco.replaceChildren();
  for (const l of locations) {
    const tr = document.createElement("tr");
    const p = l.recommendation.priority;
    tr.append(
      cell(l.location),
      cell(l.count),
      cell(fmt(l.avg_level_db, 1)),
      cell(`${fmt(l.pct_bising, 0)}%`),
      cell(`${hourText(l.noisiest_hour)} (n=${l.noisiest_hour_count})`),
      cell(l.dominant_class || "-"),
      badgeCell(p, PRIORITY_LABEL[p] || p),
    );
    body.appendChild(tr);

    const li = document.createElement("li");
    const badge = document.createElement("span");
    badge.className = `badge ${p}`;
    badge.textContent = PRIORITY_LABEL[p] || p;
    const text = document.createElement("span");
    text.textContent = l.recommendation.text;
    li.append(badge, text);
    reco.appendChild(li);
  }
  document.getElementById("loc-empty").hidden = locations.length > 0;
  drawHourChart();
}

async function loadStats() {
  const s = await api.stats(30);
  document.getElementById("stat-total").textContent = s.total_recordings;
  document.getElementById("stat-level").textContent = s.avg_level_db === null ? "-" : `${fmt(s.avg_level_db, 1)} dB(A)`;
  document.getElementById("stat-bising").textContent =
    s.total_recordings === 0 ? "-" : `${s.bising_count} (${((100 * s.bising_count) / s.total_recordings).toFixed(0)}%)`;
  document.getElementById("stat-conf").textContent =
    s.avg_confidence === null ? "-" : `${(s.avg_confidence * 100).toFixed(1)}%`;

  classChart = drawChart(classChart, "chart-class", "bar", s.per_class.map((x) => x.class), s.per_class.map((x) => x.count), "Jumlah");
  dayChart = drawChart(dayChart, "chart-day", "line", s.per_day.map((x) => x.date), s.per_day.map((x) => x.count), "Rekaman");

  const body = document.getElementById("model-body");
  body.replaceChildren();
  for (const m of s.per_model) {
    const tr = document.createElement("tr");
    tr.append(cell(m.model), cell(m.count), cell(fmt(m.avg_confidence, 3)), cell(fmt(m.avg_processing_time_ms, 1)));
    body.appendChild(tr);
  }
  document.getElementById("empty-note").hidden = s.total_recordings > 0;
  renderLocations(s);
}

async function loadRecordings() {
  const data = await api.recordings({
    page: currentPage,
    limit: PAGE_SIZE,
    cls: filterClass.value,
    location: filterLocation.value,
    status: filterStatus.value,
  });
  const body = document.getElementById("rec-body");
  body.replaceChildren();
  for (const r of data.items) {
    const tr = document.createElement("tr");
    tr.append(
      cell(new Date(r.recorded_at || r.created_at).toLocaleString("id-ID", { timeZone: appTimezone })),
      cell(r.location_name || "-"),
      cell(r.filename),
      cell(r.predicted_class),
      cell(`${(r.confidence * 100).toFixed(1)}%`),
      cell(r.level_db === null || r.level_db === undefined ? "-" : r.level_db.toFixed(1)),
      r.status ? badgeCell(r.status, r.status === "bising" ? "Bising" : "Normal") : cell("-"),
      cell(r.true_label || "-"),
      cell(r.model_name),
    );
    body.appendChild(tr);
  }
  const totalPages = Math.max(1, Math.ceil(data.total / PAGE_SIZE));
  document.getElementById("page-info").textContent = `Halaman ${data.page} dari ${totalPages} (${data.total} rekaman)`;
  document.getElementById("prev-btn").disabled = data.page <= 1;
  document.getElementById("next-btn").disabled = data.page >= totalPages;
}

async function run(task) {
  dashMessage.textContent = "";
  try {
    await task();
  } catch (err) {
    dashMessage.textContent = err.message;
    dashMessage.className = "message error";
  }
}

// Statistik dimuat dulu agar zona waktu dan daftar lokasi tersedia untuk tabel rekaman.
async function loadDashboard() {
  await run(async () => {
    await loadStats();
    await loadRecordings();
  });
}

for (const filter of [filterClass, filterLocation, filterStatus]) {
  filter.addEventListener("change", () => { currentPage = 1; run(loadRecordings); });
}
hourLocation.addEventListener("change", drawHourChart);
document.getElementById("prev-btn").addEventListener("click", () => { currentPage -= 1; run(loadRecordings); });
document.getElementById("next-btn").addEventListener("click", () => { currentPage += 1; run(loadRecordings); });
document.getElementById("refresh-btn").addEventListener("click", loadDashboard);
