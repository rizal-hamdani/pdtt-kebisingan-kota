"""Rekomendasi keputusan sederhana berbasis aturan untuk dashboard per lokasi.

Ini saran awal untuk membantu petugas memprioritaskan pengawasan, bukan keputusan final.
Nilai dB berasal dari rekaman ponsel yang belum terkalibrasi (lihat docs/api-spec.md).
"""

MIN_SAMPLES = 5

LABELS = {
    "car_horn": "klakson",
    "engine_idling": "mesin menyala diam",
    "drilling": "pengeboran",
    "jackhammer": "alat pemecah beton (jackhammer)",
    "siren": "sirene",
    "street_music": "musik jalanan",
    "dog_bark": "gonggongan anjing",
    "children_playing": "anak bermain",
    "air_conditioner": "pendingin udara",
    "gun_shot": "tembakan",
}

ACTIONS = {
    "car_horn": "Pertimbangkan rambu larangan membunyikan klakson dan penertiban lalu lintas.",
    "engine_idling": "Imbau pengemudi mematikan mesin saat menunggu, terutama di area parkir dan terminal.",
    "drilling": "Atur jam pekerjaan konstruksi agar tidak bertepatan dengan jam ramai.",
    "jackhammer": "Atur jam pekerjaan pemecahan beton dan minta izin kerja yang membatasi waktu.",
    "siren": "Sirene umumnya terkait keadaan darurat; evaluasi sumber yang sering berbunyi tanpa keperluan.",
    "street_music": "Tetapkan izin, batas volume, dan jam pertunjukan musik jalanan.",
}
DEFAULT_ACTION = "Identifikasi sumbernya di lapangan lalu tetapkan aturan jam dan batas volume."


def _label(cls):
    return LABELS.get(cls, cls or "tidak diketahui")


def _hour_text(hour):
    return f"{hour:02d}.00-{hour:02d}.59" if hour is not None else "-"


def recommend(loc: dict, limit_db: float) -> dict:
    """Kembalikan {"priority": ..., "text": ...} untuk satu lokasi (hasil pipelines.per_location)."""
    name, n = loc["location"], loc["count"]
    if n < MIN_SAMPLES:
        return {
            "priority": "data_kurang",
            "text": f"{name}: baru {n} rekaman. Tambahkan minimal {MIN_SAMPLES} rekaman agar rekomendasi andal.",
        }

    pct, avg = loc["pct_bising"], loc["avg_level_db"]
    source = _label(loc["dominant_class"])
    hours = _hour_text(loc["noisiest_hour"])
    action = ACTIONS.get(loc["dominant_class"], DEFAULT_ACTION)

    if pct >= 50 or avg >= limit_db:
        return {
            "priority": "tinggi",
            "text": (
                f"{name}: {pct:.0f}% rekaman melampaui {limit_db:.0f} dB(A) (rata-rata {avg:.1f} dB). "
                f"Prioritaskan pengawasan pada pukul {hours}. Sumber dominan: {source}. {action}"
            ),
        }
    if pct >= 20:
        return {
            "priority": "sedang",
            "text": (
                f"{name}: {pct:.0f}% rekaman melampaui {limit_db:.0f} dB(A). "
                f"Pantau terutama pukul {hours}. Sumber dominan: {source}. {action}"
            ),
        }
    return {
        "priority": "rendah",
        "text": f"{name}: umumnya di bawah ambang (rata-rata {avg:.1f} dB). Lanjutkan pemantauan berkala.",
    }
